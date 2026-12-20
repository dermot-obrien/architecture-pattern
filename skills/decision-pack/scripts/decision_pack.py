#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Dermot O'Brien
# SPDX-License-Identifier: Apache-2.0
"""Build and verify auditable decision packs: an A4 PDF, a frozen source snapshot and checksums.

A decision pack is a folder holding index.md (the decision brief, with front matter whose id
names the pack) and bill-of-architecture.json (the artefacts the decision covers and the files
of each that are pinned). build writes three files beside them:

  <slug>-v<version>-decision-pack.pdf  A4 landscape: cover and contents, the brief, the focal
                                       artefacts in full, a summary card for every other
                                       artefact, and a verification appendix; every page
                                       stamped with the pack, its classification and digests;
                                       the bill and a pack manifest embedded as attachments
  <slug>-v<version>-snapshot.zip       every pinned source file, deterministic, verifiable
                                       with no git
  <slug>-v<version>.sha256             checksums of the PDF and the zip

Style comes from a deck theme's CSS custom properties, and the organisation's context
(classification, standard, catalogue, time zone, identifier names) from [suite.decision-pack]
of .agents/skill-bindings.toml. Nothing about any organisation is written here.

Usage:
  python decision_pack.py list
  python decision_pack.py build DP-ABB-001 [DP-SBB-002 ...] | --all
  python decision_pack.py verify DP-ABB-001 [...] | --all [--record-only]
  python decision_pack.py doctor
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import html as html_lib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import tomllib
import zipfile
from pathlib import Path
from urllib.parse import unquote

VERSION = "0.1.0"
SKILL_DIR = Path(__file__).resolve().parent.parent
BASE_CSS = SKILL_DIR / "assets" / "pack.css"
ZIP_DATE = (1980, 1, 1, 0, 0, 0)
SKIP_DIRS = {"node_modules", ".git", "build", ".docusaurus", "dist", ".agents", "__pycache__"}

DEFAULTS: dict[str, object] = {
    "roots": "..",
    "idPattern": r"^DP-",
    "theme": "",
    "styles": "",
    "organisation": "",
    "classification": "",
    "standard": "",
    "standardDoc": "",
    "catalogueName": "the published catalogue",
    "documentBase": "",
    "timezone": "",
    "names": "",
    "plainIdentifiers": None,
    "focalSections": "Summary,Features,Integration Points,Internals,Risks,Controls and Guardrails",
    "summarySection": "Summary",
    "summaryCut": "",
    "focalDiagrams": "components.svg=Structure;components-decisions.svg=Decisions overlay;"
                     "components-risks.svg=Risks overlay;components-controls.svg=Controls overlay",
    "kindLabels": "abb=Architecture Building Block (ABB);sbb=Solution Building Block (SBB)",
    "browser": "",
}

NEUTRAL_TOKENS = {
    "--font-body": 'system-ui, "Segoe UI", Roboto, Helvetica, Arial, sans-serif',
    "--font-mono": 'ui-monospace, Consolas, monospace',
    "--slide-fg": "#1b2438",
    "--heading": "#1f3a5f",
    "--on-heading": "#ffffff",
    "--accent": "#8fa9c9",
    "--accent-deep": "#4a6585",
    "--accent-wash": "#f2f5f9",
    "--rule": "#d5dbe3",
    "--row-alt": "#f7f9fb",
    "--code-inline-bg": "#eef2f6",
    "--pack-muted": "#555e70",
    "--pack-band": "linear-gradient(90deg, var(--heading) 0%, var(--accent-deep) 55%, var(--accent) 100%)",
}

BROWSERS = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
]
BROWSER_NAMES = ["google-chrome", "chromium", "chromium-browser", "chrome", "msedge", "microsoft-edge"]


# --------------------------------------------------------------------------------------------
# Workspace and bindings
# --------------------------------------------------------------------------------------------

class Workspace:
    """The workspace root, its bindings and the resolved [suite.decision-pack] settings."""

    def __init__(self, root: Path | None = None):
        start = (root or Path.cwd()).resolve()
        bindings = None
        for d in [start, *start.parents]:
            if (d / ".agents" / "skill-bindings.toml").is_file():
                bindings = d / ".agents" / "skill-bindings.toml"
                break
        self.bindings_file = bindings
        self.bindings_dir = bindings.parent if bindings else start / ".agents"
        self.root = bindings.parent.parent if bindings else start
        data = tomllib.loads(bindings.read_text(encoding="utf-8")) if bindings else {}
        suite = data.get("suite", {})
        own = suite.get("decision-pack", {})
        deck = suite.get("markdown-deck", {})
        cfg = dict(DEFAULTS)
        cfg.update({k: v for k, v in own.items()})
        if not cfg["theme"] and deck.get("theme"):
            cfg["theme"] = deck["theme"]
        if not cfg["documentBase"] and deck.get("documentBase"):
            cfg["documentBase"] = deck["documentBase"]
        if cfg["plainIdentifiers"] is None:
            cfg["plainIdentifiers"] = bool(cfg["names"])
        self.cfg = cfg
        self.unknown = sorted(k for k in own if k not in DEFAULTS)

    def path(self, value: str) -> Path:
        """A path from the bindings, relative to the bindings file."""
        return (self.bindings_dir / value).resolve()

    def rel(self, p: Path) -> str:
        return p.resolve().relative_to(self.root).as_posix()

    @property
    def doc_base(self) -> str:
        return str(self.cfg["documentBase"] or "").rstrip("/")

    def roots(self) -> list[Path]:
        return [self.path(r.strip()) for r in str(self.cfg["roots"]).split(",") if r.strip()]

    def pairs(self, key: str) -> list[tuple[str, str]]:
        out = []
        for part in str(self.cfg[key]).split(";"):
            if "=" in part:
                a, b = part.split("=", 1)
                out.append((a.strip(), b.strip()))
        return out

    def tz(self) -> dt.tzinfo:
        name = str(self.cfg["timezone"] or "")
        if name:
            from zoneinfo import ZoneInfo
            return ZoneInfo(name)
        return dt.datetime.now().astimezone().tzinfo  # type: ignore[return-value]


# --------------------------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------------------------

def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def split_front_matter(text: str) -> tuple[dict, str]:
    m = re.match(r"^---\r?\n([\s\S]*?)\r?\n---\r?\n", text)
    if not m:
        return {}, text
    import yaml
    try:
        fm = yaml.safe_load(m.group(1)) or {}
    except yaml.YAMLError:
        fm = {}
    return (fm if isinstance(fm, dict) else {}), text[m.end():]


def clean_deck_comments(text: str) -> str:
    return re.sub(r"<!--\s*/?deck:[\s\S]*?-->", "", text)


def extract_sections(body: str, wanted: list[str]) -> str:
    """Selected ## sections, verbatim, in the order asked for."""
    by_name: dict[str, str] = {}
    for part in re.split(r"(?m)^(?=## )", body):
        m = re.match(r"^##\s+([^\r\n]+)", part)
        if m:
            by_name[m.group(1).strip().lower()] = part.strip()
    return "\n\n".join(by_name[n.lower()] for n in wanted if n.lower() in by_name)


def esc(value: object) -> str:
    return html_lib.escape("" if value is None else str(value))


# --------------------------------------------------------------------------------------------
# Links, images and identifiers
# --------------------------------------------------------------------------------------------

def published_route(ws: Workspace, md_path: Path) -> str | None:
    """The route a Markdown file publishes at, by Docusaurus's rules: slug, then id, then path."""
    try:
        rel = md_path.resolve().relative_to(ws.root).as_posix()
    except ValueError:
        return None
    folder = rel.rsplit("/", 1)[0] if "/" in rel else ""
    is_index = bool(re.search(r"(^|/)(index|README)\.(md|mdx)$", rel, re.I))
    fm: dict = {}
    if md_path.is_file():
        fm, _ = split_front_matter(md_path.read_text(encoding="utf-8"))
    slug = fm.get("slug")
    if isinstance(slug, str) and slug:
        return slug.strip("/") if slug.startswith("/") else f"{folder}/{slug.strip('/')}".strip("/")
    if is_index:
        return folder
    doc_id = fm.get("id")
    stem = re.sub(r"\.(md|mdx)$", "", rel.rsplit("/", 1)[-1], flags=re.I)
    leaf = str(doc_id) if isinstance(doc_id, (str, int)) and str(doc_id) else stem
    return f"{folder}/{leaf}".strip("/")


def rewrite_md_links(ws: Workspace, text: str, base_dir: Path) -> str:
    """Relative links to Markdown pages become links to the published catalogue."""
    if not ws.doc_base:
        return text

    def repl(m: re.Match[str]) -> str:
        label, href = m.group(1), m.group(2)
        if re.match(r"^(https?:|mailto:|#)", href, re.I):
            return m.group(0)
        target, *frag = href.split("#", 1)
        if not re.search(r"\.(md|mdx)$", target, re.I):
            return m.group(0)
        route = published_route(ws, (base_dir / unquote(target)).resolve())
        if route is None:
            return m.group(0)
        suffix = f"#{frag[0]}" if frag else ""
        path = f"/{route}" if route else ""
        return f"[{label}]({ws.doc_base}{path}/{suffix})"

    return re.sub(r"(?<!!)\[([^\]]+)\]\(([^)\s]+)\)", repl, text)


def rewrite_img_paths(text: str, base_dir: Path) -> str:
    def repl(m: re.Match[str]) -> str:
        alt, href = m.group(1), m.group(2)
        if re.match(r"^(https?:|data:|file:)", href, re.I):
            return m.group(0)
        full = (base_dir / unquote(href)).resolve()
        if not full.exists():
            return f"*[Image missing: {href}]*"
        return f"![{alt}]({full.as_uri()})"

    return re.sub(r"!\[([^\]]*)\]\(([^)\s]+)\)", repl, text)


CODE_SPAN = re.compile(r"`([^`\n]+)`")
# Short reference-like tokens read as plain text, not code: identifiers (optionally with a
# catalogue prefix and a name), short codes, versions and dates.
PLAIN_TOKEN = re.compile(
    r"^(?:[a-z]{2,6}:)?[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+$"
    r"|^[A-Z]{1,4}\d+[A-Za-z0-9]*$"
    r"|^v?\d+(?:\.\d+)+$"
    r"|^\d{4}-\d{2}-\d{2}$"
    r"|^(?:[a-z]{2,6}:)?[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+ [A-Z][\w &()/.,'-]*$"
)


def identifier_names(ws: Workspace) -> dict[str, str]:
    """Every identifier's name, from the command or JSON file [suite.decision-pack] names gives."""
    spec = str(ws.cfg["names"] or "").strip()
    if not spec:
        return {}
    if spec.lower().endswith(".json") and " " not in spec:
        return json.loads(ws.path(spec).read_text(encoding="utf-8"))
    res = subprocess.run(shlex.split(spec, posix=os.name != "nt"), cwd=ws.bindings_dir,
                         capture_output=True, text=True, encoding="utf-8")
    if res.returncode != 0 or not res.stdout.strip():
        print(f"warning: names command failed: {res.stderr.strip()[:200]}", file=sys.stderr)
        return {}
    return json.loads(res.stdout)


def humanise_identifiers(md_text: str, names: dict[str, str], plain: bool) -> str:
    """Identifiers out of code and named at their first mention in a line (a paragraph or row)."""
    if not plain and not names:
        return md_text
    out, fenced = [], False
    for line in md_text.split("\n"):
        if line.lstrip().startswith("```"):
            fenced = not fenced
            out.append(line)
            continue
        if fenced:
            out.append(line)
            continue
        seen: set[str] = set()
        cells = ([re.sub(r"[*_`]", "", re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", c)).strip().lower()
                  for c in line.strip().strip("|").split("|")] if line.lstrip().startswith("|") else [])

        def repl(m: re.Match[str]) -> str:
            token = m.group(1).strip()
            name = names.get(token)
            if name:
                n = name.lower()
                after = re.sub(r"[*_`]", "", line[m.end():]).lower().lstrip(" (:,\u2014\u2013-")
                before = re.sub(r"[*_`]", "", line[:m.start()]).lower().rstrip(" (:,\u2014\u2013-")
                beside = after.startswith(n) or before.endswith(n) or n in cells
                first = token not in seen and not beside
                seen.add(token)
                return f"{token} {name}" if first else token
            if plain and PLAIN_TOKEN.match(token):
                seen.add(token.split(" ", 1)[0])
                return token
            return m.group(0)

        out.append(CODE_SPAN.sub(repl, line))
    return "\n".join(out)


# --------------------------------------------------------------------------------------------
# Markdown to paginated HTML
# --------------------------------------------------------------------------------------------

SHORT_TABLE_ROWS = 12
SHORT_LIST_ITEMS = 10
TRAILING_NOTE_CHARS = 600


def md_to_html(md_text: str, names: dict[str, str], plain: bool) -> str:
    import markdown as md_lib
    return md_lib.markdown(humanise_identifiers(md_text, names, plain),
                           extensions=["tables", "fenced_code", "sane_lists"], output_format="html5")


def paginate(body_html: str, section_breaks: bool = False) -> str:
    """Keep headings with what they introduce, so pages break between blocks.

    A diagram, or a table of up to SHORT_TABLE_ROWS rows, stays on one page with the heading
    and lead paragraphs above it. A longer table may break between rows, but its heading and
    lead stay with its first rows. A list of up to SHORT_LIST_ITEMS items is not split, and a
    short note under a kept table stays with it. With section_breaks every h2 after the first
    starts a new page.
    """
    from bs4 import BeautifulSoup, Tag

    def is_heading(t: Tag) -> bool:
        return t.name in ("h2", "h3", "h4")

    def is_figure(t: Tag) -> bool:
        return t.name == "p" and t.find("img") is not None and not t.get_text(strip=True)

    def is_lead(t: Tag) -> bool:
        return t.name in ("p", "blockquote", "ul", "ol") and not is_figure(t)

    soup = BeautifulSoup(f"<div id='paginate-root'>{body_html}</div>", "html.parser")
    root = soup.find(id="paginate-root")
    blocks = [c.extract() for c in list(root.children)]
    out: list = []

    def take_lead() -> list:
        run: list = []
        leads = 0
        while out and isinstance(out[-1], Tag):
            prev = out[-1]
            if is_heading(prev):
                run.insert(0, out.pop())
                while out and isinstance(out[-1], Tag) and is_heading(out[-1]):
                    run.insert(0, out.pop())
                return run
            if is_lead(prev) and leads < 3:
                run.insert(0, out.pop())
                leads += 1
                continue
            break
        while len(run) > 1:
            out.append(run.pop(0))
        return run

    def wrap(children: list, cls: str) -> Tag:
        div = soup.new_tag("div", attrs={"class": cls})
        for c in children:
            div.append(c)
        return div

    for b in blocks:
        if not isinstance(b, Tag):
            if str(b).strip():
                out.append(b)
            continue
        if is_figure(b):
            out.append(wrap(take_lead() + [b], "keep"))
        elif b.name == "table":
            rows = len(b.select("tbody tr")) or len(b.find_all("tr"))
            lead = take_lead()
            if rows <= SHORT_TABLE_ROWS:
                out.append(wrap(lead + [b], "keep"))
            else:
                if lead:
                    out.append(wrap(lead, "keep with-next"))
                b["class"] = (b.get("class") or []) + ["after-lead"]
                out.append(b)
        elif b.name in ("ul", "ol") and len(b.find_all("li", recursive=False)) <= SHORT_LIST_ITEMS:
            lead = take_lead() if out and isinstance(out[-1], Tag) and is_heading(out[-1]) else []
            out.append(wrap(lead + [b], "keep"))
        elif (b.name == "p" and len(b.get_text()) <= TRAILING_NOTE_CHARS and out
              and isinstance(out[-1], Tag) and "keep" in (out[-1].get("class") or [])
              and "with-next" not in out[-1].get("class")
              and out[-1].find("table", recursive=False) is not None):
            out[-1].append(b)
        else:
            out.append(b)

    if section_breaks:
        seen_h2 = False
        for node in out:
            if not isinstance(node, Tag):
                continue
            first = node
            while first.name == "div" and first.find(True, recursive=False) is not None:
                first = first.find(True, recursive=False)
            if first.name == "h2":
                if seen_h2:
                    node["class"] = (node.get("class") or []) + ["newpage"]
                seen_h2 = True
    return "\n".join(str(n) for n in out)


# --------------------------------------------------------------------------------------------
# Style: theme tokens
# --------------------------------------------------------------------------------------------

TOKEN_RE = re.compile(r"(--[A-Za-z0-9-]+)\s*:\s*([^;}{]+);")


def theme_tokens(ws: Workspace) -> dict[str, str]:
    """The neutral tokens, overridden by the theme's and then the extra styles' custom properties."""
    tokens = dict(NEUTRAL_TOKENS)
    for key in ("theme", "styles"):
        value = str(ws.cfg[key] or "")
        if value:
            p = ws.path(value)
            if not p.is_file():
                raise SystemExit(f"[suite.decision-pack] {key}: {p} not found")
            for name, val in TOKEN_RE.findall(p.read_text(encoding="utf-8")):
                tokens[name] = val.strip()
    return tokens


def stylesheet(tokens: dict[str, str]) -> str:
    root = ":root {\n" + "\n".join(f"  {k}: {v};" for k, v in tokens.items()) + "\n}\n"
    return root + BASE_CSS.read_text(encoding="utf-8")


def token_rgb(tokens: dict[str, str], name: str, fallback: tuple[float, float, float]) -> tuple[float, float, float]:
    """A colour token as an RGB triple of 0-1 floats, for the page stamps."""
    v = tokens.get(name, "")
    m = re.fullmatch(r"#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})", v.strip())
    if m:
        h = m.group(1)
        if len(h) == 3:
            h = "".join(c * 2 for c in h)
        return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))  # type: ignore[return-value]
    m = re.fullmatch(r"rgba?\(\s*(\d+)[ ,]+(\d+)[ ,]+(\d+).*\)", v.strip())
    if m:
        return tuple(int(m.group(i)) / 255 for i in (1, 2, 3))  # type: ignore[return-value]
    return fallback


# --------------------------------------------------------------------------------------------
# Packs
# --------------------------------------------------------------------------------------------

class Pack:
    """A pack folder: its brief's front matter, its bill of architecture and its file names."""

    def __init__(self, ws: Workspace, folder: Path):
        self.ws = ws
        self.dir = folder
        self.fm, _ = split_front_matter((folder / "index.md").read_text(encoding="utf-8"))
        self.id = str(self.fm.get("id"))
        self.boa_path = folder / "bill-of-architecture.json"
        self.boa = json.loads(self.boa_path.read_text(encoding="utf-8"))
        spec = self.fm.get("pack") or {}
        self.spec = spec if isinstance(spec, dict) else {}
        self.version = str(self.fm.get("version") or self.boa.get("version") or "0.0")
        default_slug = re.sub(r"^DP-", "", self.id) if self.id.startswith("DP-") else self.id
        self.slug = str(self.spec.get("slug") or default_slug)
        self.stem = f"{self.slug}-v{self.version}"
        self.pdf = folder / f"{self.stem}-decision-pack.pdf"
        self.zip = folder / f"{self.stem}-snapshot.zip"
        self.sums = folder / f"{self.stem}.sha256"

    @property
    def title(self) -> str:
        return str(self.fm.get("title") or self.id)

    @property
    def items(self) -> list[dict]:
        return list(self.boa.get("governance_constructs", [])) + list(self.boa.get("artefacts", []))

    def companion_id(self) -> str | None:
        pin = (self.boa.get("dependency_version_pins") or {}).get("companion_decision_pack") or {}
        return pin.get("id")

    def read_sums(self) -> dict[str, str]:
        out = {}
        if self.sums.is_file():
            for line in self.sums.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    digest, name = line.split(None, 1)
                    out[name.strip()] = digest
        return out


def find_packs(ws: Workspace) -> dict[str, Pack]:
    pattern = re.compile(str(ws.cfg["idPattern"]))
    packs: dict[str, Pack] = {}
    for root in ws.roots():
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
            if "bill-of-architecture.json" in filenames and "index.md" in filenames:
                try:
                    pack = Pack(ws, Path(dirpath))
                except (json.JSONDecodeError, OSError) as exc:
                    print(f"warning: {dirpath}: {exc}", file=sys.stderr)
                    continue
                if pattern.search(pack.id):
                    packs[pack.id] = pack
    return packs


def item_digest(folder: Path, files: list[str]) -> tuple[str, dict[str, str]]:
    """An artefact's digest: SHA-256 over '<file>\\0<file sha256>\\n' for each pinned file in order."""
    h = hashlib.sha256()
    full: dict[str, str] = {}
    for fn in files:
        fh = sha256_file(folder / fn)
        full[fn] = fh
        h.update(fn.encode() + b"\0" + fh.encode() + b"\n")
    return h.hexdigest(), full


def root_digest(items: list[dict]) -> str:
    """SHA-256 over '<id>:<version>:<artefact sha256>\\n' in bill order."""
    h = hashlib.sha256()
    for item in items:
        h.update(f"{item['id']}:{item['version']}:{item['digest_sha256']}\n".encode())
    return h.hexdigest()


def refresh_bill(pack: Pack, freeze_utc: str, freeze_local: str, pin: dict | None) -> dict:
    """Bring the bill up to date: each artefact's state from its own front matter, digests from
    its files, endorsements from the brief, and the companion pin from the companion's record."""
    ws, boa = pack.ws, pack.boa
    for item in pack.items:
        folder = ws.root / item["dir"]
        doc = folder / "index.md"
        if doc.is_file():
            fm, _ = split_front_matter(doc.read_text(encoding="utf-8"))
            gov = fm.get("governance") if isinstance(fm.get("governance"), dict) else {}
            prov = fm.get("provenance") if isinstance(fm.get("provenance"), dict) else {}
            for key, value in (("version", fm.get("version")), ("status", fm.get("status")),
                               ("governance_stage", gov.get("stage")), ("review_state", prov.get("review_state"))):
                if value not in (None, ""):
                    item[key] = str(value)
        dig, full = item_digest(folder, list(item.get("files_sha256") or item.get("files") or ["index.md"]))
        item["digest"] = dig[:16]
        item["digest_sha256"] = dig
        item["files"] = {k: v[:12] for k, v in full.items()}
        item["files_sha256"] = full

    full_root = root_digest(pack.items)
    gov = pack.fm.get("governance") if isinstance(pack.fm.get("governance"), dict) else {}
    boa.pop("endorsers", None)
    boa.update({
        "pack_id": pack.id,
        "version": pack.version,
        "endorsements": [
            {k: ("" if e.get(k) is None else str(e.get(k))) for k in ("role", "by", "date", "outcome")}
            for e in (gov.get("endorsements") or []) if isinstance(e, dict)
        ],
        "root_digest": full_root[:24],
        "root_digest_sha256": full_root,
        "freeze_timestamp_utc": freeze_utc,
        "freeze_timestamp_local": freeze_local,
        "classification": ws.cfg["classification"],
        "archival_standard": ws.cfg["standard"],
        "decision_pack_index": {"path": ws.rel(pack.dir / "index.md"), "sha256": sha256_file(pack.dir / "index.md")},
    })
    boa.pop("freeze_timestamp_nz", None)
    basis = [str(b) for b in (pack.spec.get("basis") or [])]
    if ws.cfg["standardDoc"]:
        std = ws.rel(ws.path(str(ws.cfg["standardDoc"])))
        if std not in basis:
            basis.insert(0, std)
    entries = []
    for rel in basis:
        fp = ws.root / rel
        if not fp.is_file():
            raise SystemExit(f"{pack.id}: basis file {rel} not found")
        entries.append({"path": rel, "bytes": fp.stat().st_size, "sha256": sha256_file(fp)})
    boa["basis_files"] = entries

    if pin:
        comp = boa["dependency_version_pins"]["companion_decision_pack"]
        comp.update({k: pin[k] for k in ("version", "root_digest", "root_digest_sha256", "pdf_file",
                                         "pdf_sha256", "snapshot_zip_file", "snapshot_zip_sha256")})
        by_id = {a["id"]: a for a in pin["items"]}
        for pb in boa["dependency_version_pins"].get("pinned_blocks", []):
            if pb["id"] in by_id:
                a = by_id[pb["id"]]
                pb.update({"version": a["version"], "digest": a["digest"], "digest_sha256": a["digest_sha256"]})
                for key in ("status", "governance_stage", "review_state"):
                    if a.get(key) not in (None, ""):
                        pb[key] = a[key]
    pack.boa_path.write_text(json.dumps(boa, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return boa


def verify_text(ws: Workspace, boa: dict) -> str:
    return (
        "Auditable decision pack: frozen source snapshot\n"
        "================================================\n"
        f"Pack               : {boa['pack_id']}\n"
        f"Version            : {boa['version']}\n"
        f"Frozen (UTC)       : {boa['freeze_timestamp_utc']}\n"
        f"Frozen (local)     : {boa['freeze_timestamp_local']}\n"
        f"Root digest SHA256 : {boa['root_digest_sha256']}\n"
        + (f"Standard           : {ws.cfg['standard']}\n" if ws.cfg["standard"] else "")
        + "\nOffline verification (no git needed)\n"
        "------------------------------------\n"
        "1. Check the PDF and this zip against <pack>.sha256:\n"
        "     Get-FileHash <file> -Algorithm SHA256     (PowerShell)\n"
        "     sha256sum <file>                          (Linux, macOS: shasum -a 256)\n"
        "2. Extract this zip and check any source file's SHA-256 against bill-of-architecture.json\n"
        "   (also embedded in the PDF and printed in its verification appendix).\n"
        "3. An artefact's digest is SHA-256 over '<file>\\0<file sha256>\\n' for each pinned file;\n"
        "   the root digest is SHA-256 over '<id>:<version>:<artefact sha256>\\n' in bill order\n"
        "   (governance_constructs, then artefacts).\n"
    )


def snapshot_files(pack: Pack, boa: dict) -> list[str]:
    rel = {boa["decision_pack_index"]["path"], pack.ws.rel(pack.boa_path)}
    for item in pack.items:
        for fn in item["files_sha256"]:
            rel.add(f"{item['dir']}/{fn}")
    for bf in boa.get("basis_files", []):
        rel.add(bf["path"])
    return sorted(rel)


def build_snapshot_zip(pack: Pack, boa: dict) -> str:
    """A deterministic zip of every pinned source: sorted entries and a fixed date."""
    ws = pack.ws
    with zipfile.ZipFile(pack.zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        entries = [("VERIFY.txt", verify_text(ws, boa).encode("utf-8"))]
        entries += [(rel, (ws.root / rel).read_bytes()) for rel in snapshot_files(pack, boa)]
        for name, data in entries:
            zi = zipfile.ZipInfo(name, date_time=ZIP_DATE)
            zi.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(zi, data)
    return sha256_file(pack.zip)


# --------------------------------------------------------------------------------------------
# HTML sections
# --------------------------------------------------------------------------------------------

class Renderer:
    def __init__(self, ws: Workspace):
        self.ws = ws
        self.tokens = theme_tokens(ws)
        self.css = stylesheet(self.tokens)
        self.names = identifier_names(ws)
        self.plain = bool(ws.cfg["plainIdentifiers"])
        self.kinds = dict(ws.pairs("kindLabels"))

    def md(self, text: str) -> str:
        return md_to_html(text, self.names, self.plain)

    def page(self, title: str, body: str) -> str:
        return (f"<!doctype html><html lang='en'><head><meta charset='utf-8'><title>{esc(title)}</title>"
                f"<style>{self.css}</style></head><body>{body}</body></html>")

    def body_of(self, folder: Path) -> str:
        _, body = split_front_matter((folder / "index.md").read_text(encoding="utf-8"))
        body = clean_deck_comments(body)
        body = rewrite_md_links(self.ws, body, folder)
        return rewrite_img_paths(body, folder)

    def brief(self, pack: Pack) -> str:
        return paginate(self.md(self.body_of(pack.dir)), section_breaks=True)

    def focal(self, item: dict) -> str:
        folder = self.ws.root / item["dir"]
        body = self.body_of(folder)
        if item.get("print") == "full":
            content = re.sub(r"^#\s+[^\r\n]+\r?\n+", "", body, count=1)
        else:
            wanted = [s.strip() for s in str(self.ws.cfg["focalSections"]).split(",") if s.strip()]
            content = re.sub(r"!\[[^\]]*\]\([^)]+\)\r?\n*", "", extract_sections(body, wanted))
        diagrams = item.get("diagrams")
        pairs = ([(d["file"], d.get("title", d["file"])) for d in diagrams] if isinstance(diagrams, list)
                 else self.ws.pairs("focalDiagrams"))
        figs = "\n".join(
            f"<div class='page-break'><h3>{esc(item['id'])}: {esc(title)}</h3>"
            f"<img src='{(folder / f).resolve().as_uri()}' alt='{esc(title)}'></div>"
            for f, title in pairs if (folder / f).is_file()
        )
        hdr = (f"<div class='block-hdr'><div class='title'>{esc(item['id'])} {esc(item['name'])}</div>"
               f"<div class='meta'>Version <b>{esc(item['version'])}</b> · Status <b>{esc(item.get('status'))}</b>"
               f" · Stage <b>{esc(item.get('governance_stage'))}</b> · SHA-256 "
               f"<span class='hash'>{item['digest_sha256']}</span></div></div>")
        return hdr + paginate(self.md(content)) + figs

    def summaries(self, items: list[dict]) -> str:
        cards = []
        summary_name = str(self.ws.cfg["summarySection"])
        cut = str(self.ws.cfg["summaryCut"] or "")
        for item in items:
            body = self.body_of(self.ws.root / item["dir"])
            text = extract_sections(body, [summary_name])
            text = re.sub(rf"^##\s+{re.escape(summary_name)}\s*\r?\n+", "", text, count=1)
            text = re.sub(r"!\[[^\]]*\]\([^)]+\)\r?\n*", "", text)
            if cut:
                text = re.split(cut, text, maxsplit=1)[0]
            kind = str(item.get("kind", "")).lower()
            label = self.kinds.get(kind, kind.upper() or "Artefact")
            cards.append(
                f"<div class='summary-card {esc(kind)}'>"
                f"<div class='sc-head'><span class='sc-title'>{esc(item['name'])}</span>"
                f"<span class='sc-id'>{esc(item['id'])}</span></div><div class='sc-meta'>"
                f"<span><b>Type</b>{esc(label)}</span><span><b>Version</b>v{esc(item['version'])}</span>"
                f"<span><b>Status</b>{esc(item.get('status'))}</span>"
                f"<span><b>Stage</b>{esc(item.get('governance_stage'))}</span>"
                f"<span><b>SHA-256 (short)</b><code>{esc(item['digest'])}</code></span></div>"
                f"{self.md(text.strip())}</div>")
        return ("<h1>Part II: Supporting artefacts (summary)</h1>"
                "<p class='lede'>Each supporting artefact at summary level: title, summary, type, version, "
                "status, stage and digest. Their full documents are in the snapshot zip and pinned in Part III.</p>"
                + "\n".join(cards))

    def appendix(self, pack: Pack, boa: dict, zip_sha: str) -> str:
        ws = self.ws
        idx = boa["decision_pack_index"]
        rows = [f"<tr><td><b>{esc(pack.id)}</b> (brief)</td><td><code>{esc(idx['path'])}</code></td>"
                f"<td>{esc(boa['version'])}</td><td class='hash'>{idx['sha256']}</td></tr>"]
        for item in pack.items:
            for fn, fh in item["files_sha256"].items():
                rows.append(f"<tr><td><b>{esc(item['id'])}</b></td><td><code>{esc(item['dir'])}/{esc(fn)}</code></td>"
                            f"<td>{esc(item['version'])}</td><td class='hash'>{fh}</td></tr>")
        for bf in boa.get("basis_files", []):
            rows.append(f"<tr><td><b>Basis</b></td><td><code>{esc(bf['path'])}</code></td>"
                        f"<td>Frozen</td><td class='hash'>{bf['sha256']}</td></tr>")
        comp_html = ""
        comp = (boa.get("dependency_version_pins") or {}).get("companion_decision_pack")
        if comp:
            comp_html = (
                "<h2>Companion pack pin</h2>"
                f"<p>This pack does not repeat companion pack <b>{esc(comp['id'])}</b>; it pins that pack's frozen record:</p>"
                "<table><thead><tr><th>Companion record</th><th>File or identifier</th><th>SHA-256</th></tr></thead><tbody>"
                f"<tr><td>Root digest</td><td><code>{esc(comp['id'])} v{esc(comp.get('version'))}</code></td><td class='hash'>{esc(comp.get('root_digest_sha256'))}</td></tr>"
                f"<tr><td>PDF</td><td><code>{esc(comp.get('pdf_file'))}</code></td><td class='hash'>{esc(comp.get('pdf_sha256'))}</td></tr>"
                f"<tr><td>Source snapshot</td><td><code>{esc(comp.get('snapshot_zip_file'))}</code></td><td class='hash'>{esc(comp.get('snapshot_zip_sha256'))}</td></tr>"
                "</tbody></table>")
        forum = boa.get("forum") or "the forum"
        std = f" ({esc(ws.cfg['standard'])})" if ws.cfg["standard"] else ""
        return (
            "<h1>Part III: Verification appendix</h1>"
            f"<div class='callout'><strong>Point-in-time record{std}.</strong> Links in this document point to "
            f"{esc(ws.cfg['catalogueName'])}, whose pages change over time. This PDF, its embedded "
            "<code>bill-of-architecture.json</code> and <code>pack-manifest.json</code>, and the source snapshot "
            f"<code>{esc(pack.zip.name)}</code> (SHA-256 <span class='hash'>{zip_sha}</span>) are the record of "
            f"what was tabled, frozen at <b>{esc(boa['freeze_timestamp_local'])}</b>.</div>"
            "<h2>Root digest and archive</h2><table><thead><tr><th>Record</th><th>SHA-256</th></tr></thead><tbody>"
            f"<tr><td><b>Bill of architecture root digest</b></td><td class='hash'>{boa['root_digest_sha256']}</td></tr>"
            f"<tr><td><b>Source snapshot (<code>{esc(pack.zip.name)}</code>)</b></td><td class='hash'>{zip_sha}</td></tr>"
            f"<tr><td><b>This PDF</b></td><td>In <code>{esc(pack.sums.name)}</code> and the {esc(forum)} minutes: "
            "a PDF cannot carry its own checksum.</td></tr></tbody></table>"
            f"{comp_html}"
            "<h2>Source file manifest</h2><table><thead><tr><th>Artefact</th><th>Path in the snapshot</th>"
            f"<th>Ver</th><th>SHA-256</th></tr></thead><tbody>{''.join(rows)}</tbody></table>"
            "<h2>Verifying offline</h2><pre><code>"
            f"# 1. Check the PDF and snapshot against {esc(pack.sums.name)} and the minutes\n"
            f"Get-FileHash {esc(pack.pdf.name)} -Algorithm SHA256\n"
            f"Get-FileHash {esc(pack.zip.name)} -Algorithm SHA256\n\n"
            f"# 2. Extract {esc(pack.zip.name)} and check any file against the table above\n"
            "# 3. Artefact digest = SHA-256('&lt;file&gt;\\0&lt;file sha256&gt;\\n' ...)\n"
            "# 4. Root digest     = SHA-256('&lt;id&gt;:&lt;version&gt;:&lt;artefact sha256&gt;\\n' ...)</code></pre>")

    def cover(self, pack: Pack, boa: dict, zip_sha: str, toc_rows: list[dict]) -> str:
        ws = self.ws
        eyebrow = " · ".join(x for x in (ws.cfg["organisation"], boa.get("forum"), "Auditable decision record",
                                         ws.cfg["classification"]) if x)
        ends = "<br>".join(
            f"<b>{esc(e['role'] or 'Endorser')}:</b> {esc(e['by'] or 'to be named')} ({esc(e['outcome'] or 'pending')}"
            + (f", {esc(e['date'])}" if e["date"] else "") + ")"
            for e in boa.get("endorsements", [])) or "None recorded"
        trs = "".join(f"<tr><td><b>{esc(r['part'])}</b></td><td>{esc(r['title'])}</td><td>{esc(r['version'])}</td>"
                      f"<td>{esc(r['status'])}</td><td><b>{r['pages'][0]}&ndash;{r['pages'][1]}</b></td></tr>"
                      for r in toc_rows)
        subtitle = str(pack.spec.get("subtitle") or "")
        verdict = boa.get("readiness_verdict") or ""
        std = f" · <strong>Standard:</strong> {esc(ws.cfg['standard'])}" if ws.cfg["standard"] else ""
        return (
            f"<div class='banner'><div class='eyebrow'>{esc(eyebrow)}</div><h1>{esc(pack.title)}</h1>"
            + (f"<p class='sub'>{esc(subtitle)}</p>" if subtitle else "") + "</div>"
            + (f"<div class='callout'><strong>Readiness:</strong> {esc(verdict)}{std}</div>" if verdict or std else "")
            + "<div class='meta-grid'>"
            f"<div class='meta-card'><div class='k'>Pack and version</div><div class='v'><code>{esc(pack.id)}</code> · v{esc(boa['version'])}</div></div>"
            f"<div class='meta-card'><div class='k'>Frozen</div><div class='v'>{esc(boa['freeze_timestamp_local'])}<br>({esc(boa['freeze_timestamp_utc'])})</div></div>"
            f"<div class='meta-card'><div class='k'>Endorsements</div><div class='v'>{ends}</div></div>"
            f"<div class='meta-card'><div class='k'>Digests (SHA-256)</div><div class='v'><b>Root:</b> <span class='hash'>{boa['root_digest_sha256']}</span><br>"
            f"<b>Snapshot:</b> <span class='hash'>{zip_sha}</span></div></div></div>"
            "<h2>Contents</h2><table><thead><tr><th>Part</th><th>Section</th><th>Ver</th><th>Status</th><th>Pages</th></tr></thead>"
            f"<tbody>{trs}</tbody></table>"
            "<p class='lede'>The PDF carries <code>bill-of-architecture.json</code> and <code>pack-manifest.json</code> as "
            "attachments. A later condition closure or co-endorsement is issued as a numbered addendum citing this pack, "
            "its root digest and the PDF's checksum, never by overwriting this record.</p>")


# --------------------------------------------------------------------------------------------
# PDF
# --------------------------------------------------------------------------------------------

def find_browser(ws: Workspace) -> Path:
    if ws.cfg["browser"]:
        p = Path(str(ws.cfg["browser"]))
        p = p if p.is_absolute() else ws.path(str(ws.cfg["browser"]))
        if p.is_file():
            return p
        raise SystemExit(f"[suite.decision-pack] browser: {p} not found")
    if os.environ.get("DECISION_PACK_BROWSER"):
        return Path(os.environ["DECISION_PACK_BROWSER"])
    for c in BROWSERS:
        if Path(c).is_file():
            return Path(c)
    for n in BROWSER_NAMES:
        w = shutil.which(n)
        if w:
            return Path(w)
    raise SystemExit("No Chrome, Chromium or Edge found: set [suite.decision-pack] browser or DECISION_PACK_BROWSER")


def print_pdf(browser: Path, html_str: str, out_pdf: Path, tmp: Path, name: str) -> None:
    html_file = tmp / f"{name}.html"
    html_file.write_text(html_str, encoding="utf-8")
    cmd = [str(browser), "--headless=new", "--disable-gpu", "--no-sandbox", "--allow-file-access-from-files",
           "--no-pdf-header-footer", f"--print-to-pdf={out_pdf}", html_file.as_uri()]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0 or not out_pdf.exists():
        raise RuntimeError(f"browser print failed for {name}: {res.stderr}")


def stamp_and_attach(r: Renderer, parts: list[Path], pack: Pack, boa: dict, manifest: dict, zip_sha: str) -> tuple[int, str]:
    import fitz
    ws = r.ws
    doc = fitz.open()
    for p in parts:
        with fitz.open(p) as sub:
            doc.insert_pdf(sub)
    total = len(doc)
    verdict = str(boa.get("readiness_verdict") or "").replace("\u2014", "-")
    top_left = "  |  ".join(x for x in (pack.id, verdict) if x)
    top_right = "  |  ".join(x for x in (str(ws.cfg["classification"]), f"Root #{boa['root_digest'][:12]}") if x)
    bot_left = "  |  ".join(x for x in (f"Frozen {boa['freeze_timestamp_utc']}", f"Snapshot #{zip_sha[:12]}",
                                        str(ws.cfg["standard"])) if x)
    primary = token_rgb(r.tokens, "--heading", (0.12, 0.23, 0.37))
    accent = token_rgb(r.tokens, "--accent-deep", (0.29, 0.40, 0.52))
    muted = token_rgb(r.tokens, "--pack-muted", (0.33, 0.37, 0.44))
    rule = token_rgb(r.tokens, "--rule", (0.84, 0.86, 0.89))
    for i, page in enumerate(doc, start=1):
        w, h = page.rect.width, page.rect.height
        page.draw_line(fitz.Point(34, 24), fitz.Point(w - 34, 24), color=rule, width=0.6)
        page.insert_text(fitz.Point(34, 19), top_left, fontsize=7.2, fontname="helv", color=primary)
        tw = fitz.get_text_length(top_right, fontname="hebo", fontsize=7.2)
        page.insert_text(fitz.Point(w - 34 - tw, 19), top_right, fontsize=7.2, fontname="hebo", color=accent)
        page.draw_line(fitz.Point(34, h - 24), fitz.Point(w - 34, h - 24), color=rule, width=0.6)
        page.insert_text(fitz.Point(34, h - 13), bot_left, fontsize=7.0, fontname="helv", color=muted)
        pg = f"Page {i} of {total}"
        pw = fitz.get_text_length(pg, fontname="hebo", fontsize=7.2)
        page.insert_text(fitz.Point(w - 34 - pw, h - 13), pg, fontsize=7.2, fontname="hebo", color=primary)
    ends = boa.get("endorsements") or []
    doc.set_metadata({
        "title": f"{pack.id} {pack.title}",
        "subject": f"Root SHA-256 {boa['root_digest_sha256']}; snapshot SHA-256 {zip_sha}",
        "author": str(ws.cfg["organisation"] or (ends[0]["by"] if ends else "")),
        "keywords": ", ".join(x for x in ("decision pack", str(boa.get("focal_artefact") or ""), boa["root_digest"],
                                          str(ws.cfg["standard"]), str(ws.cfg["classification"])) if x),
        "creator": f"decision-pack {VERSION}",
        "producer": "decision-pack",
    })
    doc.embfile_add("bill-of-architecture.json", (json.dumps(boa, indent=2, ensure_ascii=False) + "\n").encode("utf-8"),
                    filename="bill-of-architecture.json", desc="Bill of architecture with full SHA-256 digests")
    doc.embfile_add("pack-manifest.json", (json.dumps(manifest, indent=2, ensure_ascii=False) + "\n").encode("utf-8"),
                    filename="pack-manifest.json", desc="Sections, pages and archive metadata")
    doc.save(pack.pdf, deflate=True, garbage=4)
    doc.close()
    return total, sha256_file(pack.pdf)


# --------------------------------------------------------------------------------------------
# Build
# --------------------------------------------------------------------------------------------

def pin_info(pack: Pack, boa: dict | None = None, pdf_sha: str | None = None, zip_sha: str | None = None) -> dict:
    boa = boa or pack.boa
    sums = pack.read_sums()
    return {
        "version": boa["version"], "root_digest": boa["root_digest"], "root_digest_sha256": boa["root_digest_sha256"],
        "pdf_file": pack.pdf.name, "pdf_sha256": pdf_sha or sums.get(pack.pdf.name, ""),
        "snapshot_zip_file": pack.zip.name, "snapshot_zip_sha256": zip_sha or sums.get(pack.zip.name, ""),
        "items": pack.items,
    }


def frozen_pin(pack: Pack) -> dict:
    """The record of a pack built earlier, refused if it no longer matches its sources."""
    problems = verify_pack(pack, record_only=False)
    if problems:
        raise SystemExit(f"{pack.id} cannot be pinned as it stands: " + "; ".join(problems)
                         + f". Build {pack.id} first, with the pack that pins it.")
    return pin_info(pack)


def build_pack(r: Renderer, browser: Path, pack: Pack, freeze_utc: str, freeze_local: str, pin: dict | None) -> dict:
    import fitz
    boa = refresh_bill(pack, freeze_utc, freeze_local, pin)
    zip_sha = build_snapshot_zip(pack, boa)
    gov = pack.fm.get("governance") if isinstance(pack.fm.get("governance"), dict) else {}
    stage = str(gov.get("stage") or pack.fm.get("status") or "")
    sections = [{"id": "part1-brief", "part": "Part I", "title": str(pack.spec.get("brief_title") or "Decision brief"),
                 "version": boa["version"], "status": stage, "html": r.page(f"{pack.id} brief", r.brief(pack))}]
    focal_ids = [str(f) for f in (pack.spec.get("focal") or [boa.get("focal_artefact")]) if f]
    by_id = {i["id"]: i for i in pack.items}
    for fid in focal_ids:
        if fid not in by_id:
            raise SystemExit(f"{pack.id}: focal artefact {fid} is not in its bill of architecture")
        item = by_id[fid]
        sections.append({"id": f"part2-focal-{fid.lower()}", "part": "Part II (focal)",
                         "title": f"{item['id']} {item['name']}", "version": item["version"],
                         "status": " · ".join(x for x in (item.get("status"), item.get("governance_stage")) if x),
                         "html": r.page(f"{fid}", r.focal(item))})
    supporting = [i for i in boa.get("artefacts", []) if i["id"] not in focal_ids]
    if supporting:
        sections.append({"id": "part2-supporting", "part": "Part II (supporting)",
                         "title": f"Supporting artefacts ({len(supporting)}, summary level)",
                         "version": boa["version"], "status": stage, "html": r.page("Supporting artefacts", r.summaries(supporting))})
    sections.append({"id": "part3-verification", "part": "Part III", "title": "Verification appendix",
                     "version": boa["version"], "status": str(r.ws.cfg["standard"] or "SHA-256"),
                     "html": r.page("Verification appendix", r.appendix(pack, boa, zip_sha))})

    with tempfile.TemporaryDirectory(prefix="decision-pack-") as td:
        tmp = Path(td)
        pdfs, counts = [], []
        for s in sections:
            sp = tmp / f"{s['id']}.pdf"
            print_pdf(browser, s["html"], sp, tmp, s["id"])
            with fitz.open(sp) as d:
                counts.append(len(d))
            pdfs.append(sp)
        toc_pages, toc_pdf, rows = 1, tmp / "cover.pdf", []
        for _ in range(3):  # the cover's own length decides where every later part starts
            cursor, rows = toc_pages + 1, []
            for s, n in zip(sections, counts):
                rows.append({k: s[k] for k in ("id", "part", "title", "version", "status")} | {"pages": [cursor, cursor + n - 1]})
                cursor += n
            print_pdf(browser, r.page(f"{pack.id} cover", r.cover(pack, boa, zip_sha, rows)), toc_pdf, tmp, "cover")
            with fitz.open(toc_pdf) as d:
                actual = len(d)
            if actual == toc_pages:
                break
            toc_pages = actual
        manifest = {
            "pack_id": pack.id, "focal_artefact": boa.get("focal_artefact"), "version": boa["version"],
            "classification": r.ws.cfg["classification"], "archival_standard": r.ws.cfg["standard"],
            "freeze_timestamp_utc": freeze_utc, "freeze_timestamp_local": freeze_local,
            "root_digest": boa["root_digest"], "root_digest_sha256": boa["root_digest_sha256"],
            "pdf_file": pack.pdf.name, "snapshot_zip_file": pack.zip.name, "snapshot_zip_sha256": zip_sha,
            "cover_pages": [1, toc_pages], "sections": rows, "total_pages": toc_pages + sum(counts),
            "builder": f"decision-pack {VERSION}",
        }
        total, pdf_sha = stamp_and_attach(r, [toc_pdf, *pdfs], pack, boa, manifest, zip_sha)
    pack.sums.write_text(f"{pdf_sha}  {pack.pdf.name}\n{zip_sha}  {pack.zip.name}\n", encoding="utf-8")
    print(f"built {pack.id} v{boa['version']}: {total} pages, PDF {round(pack.pdf.stat().st_size / 1024)} KB "
          f"({pdf_sha[:16]}), snapshot {round(pack.zip.stat().st_size / 1024)} KB ({zip_sha[:16]}), root {boa['root_digest']}")
    return pin_info(pack, boa, pdf_sha, zip_sha)


def build_order(packs: dict[str, Pack], wanted: list[str]) -> list[str]:
    """Wanted packs, each after any wanted pack it pins."""
    order: list[str] = []

    def visit(pid: str, trail: tuple[str, ...]) -> None:
        if pid in order:
            return
        if pid in trail:
            raise SystemExit("companion pins form a cycle: " + " -> ".join(trail + (pid,)))
        comp = packs[pid].companion_id()
        if comp and comp in wanted:
            visit(comp, trail + (pid,))
        order.append(pid)

    for pid in wanted:
        visit(pid, ())
    return order


def cmd_build(ws: Workspace, ids: list[str], all_packs: bool) -> int:
    packs = find_packs(ws)
    wanted = sorted(packs) if all_packs else ids
    missing = [p for p in wanted if p not in packs]
    if missing or not wanted:
        raise SystemExit(f"unknown pack(s): {', '.join(missing) or 'none given'}; known: {', '.join(sorted(packs)) or 'none'}")
    r, browser = Renderer(ws), find_browser(ws)
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    freeze_utc = now.isoformat().replace("+00:00", "Z")
    freeze_local = now.astimezone(ws.tz()).isoformat()
    built: dict[str, dict] = {}
    for pid in build_order(packs, wanted):
        pack = packs[pid]
        comp = pack.companion_id()
        pin = None
        if comp:
            if comp not in packs:
                raise SystemExit(f"{pid} pins {comp}, which is not a pack in this workspace")
            pin = built.get(comp) or frozen_pin(packs[comp])
        built[pid] = build_pack(r, browser, pack, freeze_utc, freeze_local, pin)
    return 0


# --------------------------------------------------------------------------------------------
# Verify, list, doctor
# --------------------------------------------------------------------------------------------

def verify_pack(pack: Pack, record_only: bool) -> list[str]:
    """Problems with a pack's record, and unless record_only, where its sources have moved on."""
    problems: list[str] = []
    boa, ws = pack.boa, pack.ws
    sums = pack.read_sums()
    for f in (pack.pdf, pack.zip):
        if not f.is_file():
            problems.append(f"{f.name} missing")
        elif sums.get(f.name) != sha256_file(f):
            problems.append(f"{f.name} does not match {pack.sums.name}")
    if problems:
        return problems
    if root_digest(pack.items) != boa.get("root_digest_sha256"):
        problems.append("root digest does not match the bill's artefact digests")
    with zipfile.ZipFile(pack.zip) as zf:
        names = set(zf.namelist())
        for item in pack.items:
            h = hashlib.sha256()
            for fn, fh in item["files_sha256"].items():
                rel = f"{item['dir']}/{fn}"
                if rel not in names:
                    problems.append(f"snapshot lacks {rel}")
                    continue
                got = sha256_bytes(zf.read(rel))
                if got != fh:
                    problems.append(f"snapshot {rel} does not match the bill")
                h.update(fn.encode() + b"\0" + got.encode() + b"\n")
            if h.hexdigest() != item["digest_sha256"]:
                problems.append(f"{item['id']} digest does not match its snapshot files")
        for bf in boa.get("basis_files", []):
            if bf["path"] not in names or sha256_bytes(zf.read(bf["path"])) != bf["sha256"]:
                problems.append(f"snapshot basis file {bf['path']} missing or changed")
    try:
        import fitz
        with fitz.open(pack.pdf) as d:
            embedded = json.loads(d.embfile_get("bill-of-architecture.json"))
        if embedded.get("root_digest_sha256") != boa.get("root_digest_sha256"):
            problems.append("the bill embedded in the PDF differs from bill-of-architecture.json")
    except Exception as exc:  # a PDF without the attachment, or no PyMuPDF
        problems.append(f"embedded bill not readable: {exc}")
    comp = (boa.get("dependency_version_pins") or {}).get("companion_decision_pack")
    if comp:
        other = find_packs(ws).get(comp["id"])
        if not other:
            problems.append(f"companion {comp['id']} not found")
        else:
            osums = other.read_sums()
            if (comp.get("root_digest_sha256") != other.boa.get("root_digest_sha256")
                    or comp.get("pdf_sha256") != osums.get(other.pdf.name)
                    or comp.get("snapshot_zip_sha256") != osums.get(other.zip.name)):
                problems.append(f"pin to {comp['id']} does not match its current record")
    if not record_only:
        for item in pack.items:
            folder = ws.root / item["dir"]
            missing = [fn for fn in item["files_sha256"] if not (folder / fn).is_file()]
            if missing:
                problems.append(f"{item['id']}: {', '.join(missing)} missing from the workspace")
                continue
            dig, _ = item_digest(folder, list(item["files_sha256"]))
            if dig != item["digest_sha256"]:
                problems.append(f"{item['id']} has changed since the pack was frozen")
        if sha256_file(pack.dir / "index.md") != boa["decision_pack_index"]["sha256"]:
            problems.append("the brief (index.md) has changed since the pack was frozen")
    return problems


def cmd_verify(ws: Workspace, ids: list[str], all_packs: bool, record_only: bool) -> int:
    packs = find_packs(ws)
    wanted = sorted(packs) if all_packs else ids
    bad = 0
    for pid in wanted:
        if pid not in packs:
            print(f"{pid}: not found")
            bad += 1
            continue
        problems = verify_pack(packs[pid], record_only)
        print(f"{pid}: " + ("ok" if not problems else "\n  " + "\n  ".join(problems)))
        bad += bool(problems)
    return 1 if bad else 0


def cmd_list(ws: Workspace) -> int:
    packs = find_packs(ws)
    if not packs:
        print("no decision packs found")
    for pid, pack in sorted(packs.items()):
        built = "built" if pack.pdf.is_file() else "not built"
        comp = pack.companion_id()
        print(f"{pid}  v{pack.version}  {ws.rel(pack.dir)}  {len(pack.items)} artefacts  {built}"
              + (f"  pins {comp}" if comp else ""))
    return 0


def cmd_doctor(ws: Workspace) -> int:
    print(f"workspace : {ws.root}")
    print(f"bindings  : {ws.bindings_file or 'none (defaults)'}")
    for k in DEFAULTS:
        print(f"  {k:17}= {ws.cfg[k]!r}")
    if ws.unknown:
        print(f"unknown keys in [suite.decision-pack]: {', '.join(ws.unknown)}")
    ok = not ws.unknown
    for mod in ("fitz", "markdown", "bs4", "yaml"):
        try:
            __import__(mod)
            print(f"python {mod:9}: ok")
        except ImportError:
            print(f"python {mod:9}: MISSING (pip install {'pymupdf' if mod == 'fitz' else 'beautifulsoup4' if mod == 'bs4' else 'pyyaml' if mod == 'yaml' else mod})")
            ok = False
    try:
        print(f"browser   : {find_browser(ws)}")
    except SystemExit as exc:
        print(f"browser   : {exc}")
        ok = False
    try:
        theme_tokens(ws)
        print("theme     : ok")
    except SystemExit as exc:
        print(f"theme     : {exc}")
        ok = False
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="decision_pack.py", description=__doc__.split("\n")[0])
    ap.add_argument("--root", type=Path, help="workspace root (default: found from the current folder)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="the packs in the workspace")
    b = sub.add_parser("build", help="build packs: PDF, snapshot zip and checksums")
    b.add_argument("ids", nargs="*")
    b.add_argument("--all", action="store_true")
    v = sub.add_parser("verify", help="check packs' records, and that their sources have not moved on")
    v.add_argument("ids", nargs="*")
    v.add_argument("--all", action="store_true")
    v.add_argument("--record-only", action="store_true", help="check the frozen record only, not the workspace")
    sub.add_parser("doctor", help="the resolved bindings and what the build needs")
    a = ap.parse_args(argv)
    ws = Workspace(a.root)
    if a.cmd == "list":
        return cmd_list(ws)
    if a.cmd == "build":
        return cmd_build(ws, a.ids, a.all)
    if a.cmd == "verify":
        return cmd_verify(ws, a.ids, a.all, a.record_only)
    return cmd_doctor(ws)


if __name__ == "__main__":
    sys.exit(main())
