#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check a solution architecture (SA) conforms to the reference architectures it realises.

    python scripts/conformance.py SA_INDEX.md [--json]
    python scripts/conformance.py --all [--json]
    python scripts/conformance.py --rules-only PATTERN_INDEX.md [--json]

Run from the workspace root. The bindings are [suite.pattern] of .agents/skill-bindings.toml,
found by searching upward from the working directory, as register.py does: register (to
find a pattern by its path column, relative to the register), patternsRoot and outputDir
(and any [suite.pattern.types.<name>] outputDir) to find one by its `<ID>-` folder, and
approvedStatuses. The SBB register is the [[catalogues]] entry at level "physical"; its
primary_abb and realises_abbs columns say which ABBs each SBB realises.

An SA names the RAs it realises in primary_ra and realises_ras (primary first, also listed),
as an SBB names primary_abb and realises_abbs. The rules:

  1  realises_ras is not empty, primary_ra is in it, and every target is an RA-NNN that
     resolves to a document. A legacy AP target is an error: the AP series is retired.
  2  When the SA's status is one of approvedStatuses, every realised RA and every composite
     it composes is at an approved status too.
  3  The effective controls of an RA are its own Controls and Guardrails (C-NNN catalogued,
     LC-NN local, keyed RA-NNN:LC-NN) plus, transitively, those of every composite it
     composes. The SA's Conformance table has exactly one row for each effective control of
     its realised and composed composites. Disposition is Inherited, Met, Compensated or
     Exception; Exception needs an ADR-NNNN in Decision; Compensated needs an LC-NN in
     Decision and Evidence. A row for a control no RA sets is a warning.
  4  Every SBB box in the SA's Building Blocks is a box of a realised RA (directly or
     through what it composes), or realises an ABB box of one, or is named in one's
     Variation Points. Anything else is an error.
  5  Composition: a composite (RA, SA, legacy AP) composes building blocks (AP, RA, SA, ABB,
     SBB); a legacy AP composes only AP and ABB; an ABB or SBB composes nothing (a page or
     register row with composes is an error); a cycle is an error; an RA composing an SA, or
     an RA or SA composing a legacy AP, is a warning. --rules-only runs this rule alone on
     any pattern document.

Output: one summary line, then one line per error and warning (or --json).

Exit 0: no errors (warnings may be printed). Exit 1: errors. Exit 2: usage or bindings.
Standard library only; Python 3.11 or newer.
"""
from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import os
import re
import sys

if sys.version_info < (3, 11):
    print(f"Python {sys.version.split()[0]} is too old: conformance.py needs 3.11 or newer.",
          file=sys.stderr)
    sys.exit(2)

import tomllib  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("pattern_register", os.path.join(HERE, "register.py"))
register = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(register)

DEFAULT_APPROVED = ["Final", "Approved", "Active", "Published"]
DISPOSITIONS = ("Inherited", "Met", "Compensated", "Exception")
# Three digits exactly: NIST's SA-11 family is unpadded and is never a solution architecture.
COMPOSITE_RE = re.compile(r"^(AP|RA|SA)-[0-9]{3}$")
BLOCK_RE = re.compile(r"^(AP|RA|SA|ABB|SBB)-[0-9]{3}$")
ATOMIC_RE = re.compile(r"^(ABB|SBB)-[0-9]{3}$")
LEAD_ID_RE = re.compile(r"^\s*`?([A-Z]+-[0-9]+(?:\.[0-9]+)?)")
SBB_ANY_RE = re.compile(r"\bSBB-[0-9]{3}\b")
ADR_RE = re.compile(r"\bADR-[0-9]{4}\b")
FENCE_RE = re.compile(r"^\s*(```|~~~)")
COMMENT_RE = re.compile(r"<!--.*?-->", re.S)


# ---------------------------------------------------------------------- documents

def _scalar(v):
    v = v.strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "'\"":
        return v[1:-1]
    return v


def _value(v):
    v = v.split(" #", 1)[0].strip() if not v.strip().startswith(("'", '"')) else v.strip()
    if v.startswith("[") and v.endswith("]"):
        return [_scalar(x) for x in v[1:-1].split(",") if x.strip()]
    if v.startswith("{") and v.endswith("}"):
        out = {}
        for part in v[1:-1].split(","):
            if ":" in part:
                k, x = part.split(":", 1)
                out[k.strip()] = _scalar(x)
        return out
    return _scalar(v)


def _parse_fm(lines):
    """Front matter with block lists folded in: a key with no inline value followed by `- x`
    lines is a list, otherwise a nested mapping."""
    if not lines or lines[0].strip() != "---":
        return {}, lines
    end = next((i for i, ln in enumerate(lines[1:], 1) if ln.strip() in ("---", "...")), None)
    if end is None:
        return {}, lines
    entries = []
    for raw in lines[1:end]:
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        entries.append((len(raw) - len(raw.lstrip()), raw.strip()))

    def build(i, indent):
        out: dict = {}
        while i < len(entries):
            ind, text = entries[i]
            if ind < indent:
                break
            m = re.match(r"^([A-Za-z_][\w-]*)\s*:\s*(.*)$", text)
            if not m:
                i += 1
                continue
            k, v = m.group(1), m.group(2)
            i += 1
            if v.strip() and not v.strip().startswith("#"):
                out[k] = _value(v)
                continue
            if i < len(entries) and entries[i][1].startswith("- ") and entries[i][0] >= ind:
                items = []
                while i < len(entries) and entries[i][1].startswith("- ") and entries[i][0] >= ind:
                    items.append(_value(entries[i][1][2:]))
                    i += 1
                out[k] = items
            elif i < len(entries) and entries[i][0] > ind:
                out[k], i = build(i, entries[i][0])
            else:
                out[k] = ""
        return out, i

    fm, _ = build(0, 0)
    return fm, lines[end + 1:]


def as_list(v) -> list:
    if v in (None, ""):
        return []
    if isinstance(v, list):
        return [str(x).strip() for x in v if str(x).strip()]
    return [x.strip() for x in re.split(r"[;,\s]+", str(v)) if x.strip()]


def lead_id(cell) -> str:
    m = LEAD_ID_RE.match(cell or "")
    return m.group(1) if m else ""


class Doc:
    """One pattern (or building block) document: its front matter and its level-2 sections."""

    def __init__(self, path):
        self.path = os.path.abspath(path)
        with open(self.path, encoding="utf-8-sig") as fh:
            text = fh.read()
        self.fm, body = _parse_fm(text.splitlines())
        body_text = COMMENT_RE.sub("", "\n".join(body))
        self.sections: dict = {}
        current, fenced = None, False
        for ln in body_text.splitlines():
            if FENCE_RE.match(ln):
                fenced = not fenced
            if not fenced and ln.startswith("## "):
                current = ln[3:].strip()
                self.sections.setdefault(current, [])
                continue
            if current is not None:
                self.sections[current].append(ln)
        self.id = self._id()

    def _id(self) -> str:
        for key in ("solution_architecture", "reference_architecture", "architecture_pattern",
                    "building_block"):
            v = self.fm.get(key)
            if isinstance(v, dict) and BLOCK_RE.match(str(v.get("id", ""))):
                return str(v["id"])
        for v in (self.fm.get("id"), lead_id(str(self.fm.get("title", ""))),
                  lead_id(str(self.fm.get("sidebar_label", "")))):
            if v and BLOCK_RE.match(str(v)):
                return str(v)
        m = re.match(r"^((?:AP|RA|SA|ABB|SBB)-[0-9]{3})(?:-|$)",
                     os.path.basename(os.path.dirname(self.path)))
        return m.group(1) if m else ""

    @property
    def kind(self) -> str:
        """AP, RA, SA, ABB or SBB: the pattern_type when declared, else the id's series."""
        t = str(self.fm.get("pattern_type", ""))
        if t == "solution-architecture":
            return "SA"
        if t == "reference-architecture":
            return "RA"
        if t == "architecture-pattern":
            return "AP"
        bb = self.fm.get("building_block")
        if isinstance(bb, dict) and str(bb.get("type", "")).upper() in ("ABB", "SBB"):
            return str(bb["type"]).upper()
        return self.id.split("-")[0] if self.id else ""

    def section(self, *names) -> list:
        for n in names:
            for k, v in self.sections.items():
                if k.lower() == n.lower():
                    return v
        return []

    def table(self, *names) -> list:
        """The first table in the named section, as a list of {header: cell} rows."""
        header, rows = None, []
        for ln in self.section(*names):
            s = ln.strip()
            if not s.startswith("|"):
                if header is not None:
                    break
                continue
            cells = [c.strip() for c in s.strip("|").split("|")]
            if header is None:
                header = cells
            elif all(re.match(r"^:?-{2,}:?$", c) for c in cells if c):
                continue
            else:
                rows.append({h.lower(): (cells[i] if i < len(cells) else "")
                             for i, h in enumerate(header)})
        return rows

    def composes(self) -> list:
        return as_list(self.fm.get("composes"))

    def status(self) -> str:
        return str(self.fm.get("status", ""))


# ---------------------------------------------------------------------- the workspace

class Workspace:
    def __init__(self, start):
        self.binding_file = register.find_bindings(start)
        raw = {}
        if self.binding_file:
            try:
                with open(self.binding_file, "rb") as fh:
                    raw = tomllib.load(fh)
            except (OSError, tomllib.TOMLDecodeError) as ex:
                raise register.UsageError(f"{self.binding_file}: {ex}")
        self.table = ((raw.get("suite") or {}).get("pattern") or {})
        self.series = register.Series("pattern", self.table, self.binding_file, start)
        self.approved = [str(s) for s in (self.table.get("approvedStatuses") or DEFAULT_APPROVED)]
        reg_path = self.series.register
        self.register = register.Register(reg_path) if reg_path and os.path.isfile(reg_path) else None
        roots = list(self.series.roots)
        for name in self.series.types:
            roots.extend(r for r in self.series.of_type(name, numbered=False).roots if r not in roots)
        self.roots = [r for r in roots if os.path.isdir(r)]
        controls = (raw.get("markdown") or {}).get("controls") or {}
        self.control_re = re.compile(rf"^(?:{controls.get('id_pattern') or 'C-[A-Z]*[0-9]{3}'})$")
        self.local_re = re.compile(rf"^(?:{controls.get('local_pattern') or 'LC-[0-9]{2,3}'})$")
        self.sbb_abbs, self.atomic_composes = {}, {}
        for cat in raw.get("catalogues") or []:
            if cat.get("entity") or cat.get("level") not in ("physical", "logical"):
                continue
            path = register.bound(self.binding_file, cat.get("path"))
            if not os.path.isfile(path):
                continue
            with open(path, encoding="utf-8-sig", newline="") as fh:
                rows = list(csv.DictReader(fh))
            col = cat.get("column") or "id"
            for row in rows:
                row = {(k or "").strip().lower(): (v or "").strip() for k, v in row.items()}
                bid = row.get(col.lower(), "")
                if not ATOMIC_RE.match(bid):
                    continue
                if row.get("composes"):
                    self.atomic_composes[bid] = (os.path.relpath(path), row["composes"])
                if cat.get("level") == "physical":
                    self.sbb_abbs[bid] = set(as_list(row.get("primary_abb"))) | \
                        set(as_list(row.get("realises_abbs")))
        self.sbb_register_bound = any(c.get("level") == "physical" for c in raw.get("catalogues") or [])
        self._docs: dict = {}

    def locate(self, pid) -> str:
        if self.register:
            for row in self.register.rows:
                if row[self.register.id_col].strip() == pid:
                    doc = self.register.resolve(self.register.get(row, "path"))
                    if doc:
                        return doc
        folder = re.compile(rf"^{re.escape(pid)}(?:-|$)")
        for root in self.roots:
            for d, dirs, files in os.walk(root):
                dirs[:] = sorted(x for x in dirs if not x.startswith(".") and x not in register.SKIP_DIRS)
                if folder.match(os.path.basename(d)) and "index.md" in files:
                    return os.path.join(d, "index.md")
        return ""

    def doc(self, pid):
        if pid not in self._docs:
            path = self.locate(pid)
            self._docs[pid] = Doc(path) if path else None
        return self._docs[pid]

    def solution_architectures(self) -> list:
        out = []
        if self.register:
            for row in self.register.rows:
                pid = row[self.register.id_col].strip()
                rtype = self.register.get(row, "type")
                if re.match(r"^SA-[0-9]{3}$", pid) and rtype in ("", "solution-architecture"):
                    out.append(pid)
        return out


# ---------------------------------------------------------------------- findings

class Report:
    def __init__(self):
        self.findings = []

    def add(self, level, subject, message, code):
        f = {"level": level, "subject": subject, "message": message, "code": code}
        if f not in self.findings:
            self.findings.append(f)

    def error(self, subject, message, code):
        self.add("error", subject, message, code)

    def warn(self, subject, message, code):
        self.add("warn", subject, message, code)

    @property
    def errors(self):
        return sum(1 for f in self.findings if f["level"] == "error")

    @property
    def warnings(self):
        return sum(1 for f in self.findings if f["level"] == "warn")


# ---------------------------------------------------------------------- rule 5: composition

def check_composition(ws, doc, rep, label=None):
    """Rule 5 on one document and every composite reachable through its composes."""
    label = label or doc.id or os.path.basename(doc.path)
    seen = set()

    def visit(d, name, trail):
        kind = d.kind
        items = d.composes()
        if kind in ("ABB", "SBB"):
            if items:
                rep.error(name, f"{name} is an {kind} and composes {', '.join(items)}: an ABB or "
                                "SBB is atomic and composes nothing", "atomic_composes")
            return
        for t in items:
            if not BLOCK_RE.match(t):
                rep.error(name, f"composes {t}, which is not a building block (AP, RA, SA, ABB "
                                "or SBB)", "composes_unknown")
                continue
            tkind = t.split("-")[0]
            if kind == "AP" and tkind not in ("AP", "ABB"):
                rep.error(name, f"{name} is an architecture pattern and composes {t}: an AP stays "
                                "technology-agnostic and may compose only AP and ABB", "ap_composes")
            if kind == "RA" and tkind == "SA":
                rep.warn(name, f"{name} composes {t}, a solution architecture: the RA becomes "
                               "single-consumer", "ra_composes_sa")
            if kind in ("RA", "SA") and tkind == "AP":
                rep.warn(name, f"{name} composes {t}, a legacy architecture pattern: the AP series "
                               "is retired; cite it under References or compose an RA",
                         "composes_ap")
            if tkind in ("ABB", "SBB"):
                if t in ws.atomic_composes:
                    src, val = ws.atomic_composes[t]
                    rep.error(t, f"{t}'s row in {src} has composes {val}: an ABB or SBB is atomic "
                                 "and composes nothing", "atomic_composes")
                continue
            if t in trail:
                cycle = trail[trail.index(t):] + [t]
                rep.error(name, f"composition cycle: {' -> '.join(cycle)}", "composes_cycle")
                continue
            child = ws.doc(t)
            if child is None:
                rep.error(name, f"composes {t}, which resolves to no document", "composes_missing")
                continue
            if t in seen:
                continue
            seen.add(t)
            visit(child, t, trail + [t])

    visit(doc, label, [label])


# ---------------------------------------------------------------------- rule 3 helpers

def own_controls(ws, d) -> list:
    """[(key, source)] for the controls in one document's Controls and Guardrails."""
    out = []
    for row in d.table("Controls and Guardrails"):
        cid = lead_id(row.get("control", ""))
        if not cid:
            continue
        if ws.control_re.match(cid):
            out.append((cid, d.id))
        elif ws.local_re.match(cid):
            out.append((f"{d.id}:{cid}", d.id))
    return out


def effective_controls(ws, pid, rep, subject, acc=None, trail=()):
    """{key: source} for a composite: its own controls, then those of what it composes."""
    acc = {} if acc is None else acc
    if pid in trail:
        return acc
    d = ws.doc(pid)
    if d is None:
        return acc
    for key, src in own_controls(ws, d):
        acc.setdefault(key, src)
    for t in d.composes():
        if COMPOSITE_RE.match(t):
            effective_controls(ws, t, rep, subject, acc, trail + (pid,))
    return acc


def ra_surface(ws, pid, acc=None, trail=()):
    """(box ids, ABB box ids, SBB ids named under Variation Points) for a composite and,
    transitively, every composite it composes."""
    acc = acc or (set(), set(), set())
    if pid in trail:
        return acc
    d = ws.doc(pid)
    if d is None:
        return acc
    boxes, abbs, variations = acc
    for row in d.table("Building Blocks"):
        bid = lead_id(row.get("building block", ""))
        if bid:
            boxes.add(bid)
            if bid.startswith("ABB-"):
                abbs.add(bid)
    for t in as_list(d.fm.get("composes")):
        if ATOMIC_RE.match(t):
            boxes.add(t)
            if t.startswith("ABB-"):
                abbs.add(t)
    variations.update(SBB_ANY_RE.findall("\n".join(d.section("Variation Points"))))
    for t in d.composes():
        if COMPOSITE_RE.match(t):
            ra_surface(ws, t, acc, trail + (pid,))
    return acc


# ---------------------------------------------------------------------- the SA rules

def check_sa(ws, doc, rep) -> dict:
    sid = doc.id or os.path.basename(doc.path)
    stats = {"controls": 0, "rows": 0, "boxes": 0}
    if not re.match(r"^SA-[0-9]{3}$", doc.id or ""):
        rep.error(sid, "the document has no SA-NNN identifier (three digits) in "
                       "solution_architecture.id, its title or its folder name", "sa_id")
    if doc.kind != "SA":
        rep.error(sid, f"pattern_type is {doc.fm.get('pattern_type') or '(none)'}, not "
                       "solution-architecture", "sa_type")
    if doc.fm.get("implements"):
        rep.warn(sid, "implements is not used on a solution architecture; name the RAs it "
                      "realises in primary_ra and realises_ras", "sa_implements")

    # 1. realises_ras
    ras = as_list(doc.fm.get("realises_ras"))
    primary = str(doc.fm.get("primary_ra") or "").strip()
    if not ras:
        rep.error(sid, "realises_ras is empty: an SA realises at least one reference "
                       "architecture", "realises_missing")
    if not primary:
        if ras:
            rep.warn(sid, f"no primary_ra; {ras[0]}, the first of realises_ras, is taken as "
                          "primary", "primary_missing")
    elif primary not in ras:
        rep.error(sid, f"primary_ra {primary} is not listed in realises_ras: list it there too, "
                       "first", "primary_unlisted")
    elif ras[0] != primary:
        rep.warn(sid, f"primary_ra {primary} is not first in realises_ras", "primary_order")
    targets = []
    for t in ras:
        if re.match(r"^AP-[0-9]{3}$", t):
            rep.error(sid, f"realises {t}, an architecture pattern: the AP series is retired and "
                           "an SA realises reference architectures (RA-NNN) only", "realises_ap")
            continue
        if not re.match(r"^RA-[0-9]{3}$", t):
            rep.error(sid, f"realises {t}, which is not a reference architecture id (RA-NNN)",
                      "realises_not_ra")
            continue
        d = ws.doc(t)
        if d is None:
            rep.error(sid, f"realises {t}, which resolves to no document", "realises_missing")
            continue
        if d.kind != "RA":
            rep.error(sid, f"realises {t}, whose pattern_type is "
                           f"{d.fm.get('pattern_type') or '(none)'}, not reference-architecture",
                      "realises_not_ra")
            continue
        targets.append(t)
    composed = [t for t in doc.composes() if COMPOSITE_RE.match(t) and ws.doc(t) is not None]
    sources = list(dict.fromkeys(targets + composed))

    # 2. approval
    if doc.status() in ws.approved:
        for t in sources:
            d = ws.doc(t)
            if d.status() not in ws.approved:
                rep.error(sid, f"{sid} is {doc.status()}, but {t} it rests on is "
                               f"{d.status() or '(no status)'}: an approved SA rests only on "
                               f"approved composites ({', '.join(ws.approved)})", "unapproved")

    # 3. conformance
    effective: dict = {}
    for t in sources:
        effective_controls(ws, t, rep, sid, effective)
    stats["controls"] = len(effective)
    rows = doc.table("Conformance")
    stats["rows"] = len(rows)
    if not doc.section("Conformance"):
        rep.error(sid, "no Conformance section: one row per effective control of the realised "
                       "RAs", "conformance_missing")
    own_local = {lead_id(r.get("control", "")) for r in doc.table("Controls and Guardrails")}
    counted: dict = {}
    for r in rows:
        cid = lead_id(r.get("control", ""))
        raw = r.get("control", "").strip().strip("`")
        m = re.match(r"^((?:RA|SA|AP)-[0-9]{3}):\s*(\S+)", raw)
        if m:
            key = f"{m.group(1)}:{m.group(2)}"
        elif cid and ws.local_re.match(cid):
            src = lead_id(r.get("source", ""))
            key = f"{src}:{cid}" if src else cid
        else:
            key = cid
        if not key:
            continue
        counted[key] = counted.get(key, 0) + 1
        disp = r.get("disposition", "").strip()
        disp_norm = next((x for x in DISPOSITIONS if x.lower() == disp.lower()), "")
        if not disp_norm:
            rep.error(sid, f"Conformance row {key}: disposition {disp or '(empty)'} is not one of "
                           f"{', '.join(DISPOSITIONS)}", "disposition")
        decision, evidence = r.get("decision", ""), r.get("evidence", "").strip()
        if disp_norm == "Exception" and not ADR_RE.search(decision):
            rep.error(sid, f"Conformance row {key} is an Exception with no ADR-NNNN in Decision",
                      "exception_adr")
        if disp_norm == "Compensated":
            lcs = re.findall(r"\bLC-[0-9]{2,3}\b", decision)
            if not lcs:
                rep.error(sid, f"Conformance row {key} is Compensated with no LC-NN in Decision",
                          "compensated_lc")
            elif not any(lc in own_local for lc in lcs):
                rep.warn(sid, f"Conformance row {key} is compensated by {', '.join(lcs)}, which is "
                              "not in this SA's Controls and Guardrails", "compensated_lc")
            if not evidence:
                rep.error(sid, f"Conformance row {key} is Compensated with no Evidence",
                          "compensated_evidence")
        if key not in effective:
            rep.warn(sid, f"Conformance row {key} is not an effective control of "
                          f"{', '.join(sources) or 'any realised RA'}", "conformance_unknown")
    for key, src in effective.items():
        n = counted.get(key, 0)
        if n == 0:
            rep.error(sid, f"no Conformance row for {key}, a control of {src}", "conformance_row")
        elif n > 1:
            rep.error(sid, f"{n} Conformance rows for {key}: exactly one per control",
                      "conformance_row")

    # 4. boxes
    boxes, abbs, variations = set(), set(), set()
    for t in sources:
        ra_surface(ws, t, (boxes, abbs, variations))
    sa_boxes = [lead_id(r.get("building block", "")) for r in doc.table("Building Blocks")]
    sa_boxes = [b for b in sa_boxes if b]
    stats["boxes"] = len(sa_boxes)
    if not ws.sbb_register_bound and any(b.startswith("SBB-") for b in sa_boxes):
        rep.warn(sid, "no SBB register is bound ([[catalogues]] level physical), so an SBB "
                      "cannot be matched to the ABB it realises", "sbb_register")
    for b in sa_boxes:
        if b.startswith("SBB-"):
            if b in boxes or b in variations or (ws.sbb_abbs.get(b, set()) & abbs):
                continue
            rep.error(sid, f"{b} is not a box of {', '.join(sources) or 'a realised RA'}, does not "
                           "realise an ABB box of one, and is not named in its Variation Points: "
                           "a departure the reference architecture does not cover", "box_unlisted")
        elif b.startswith("ABB-") and doc.status() in ws.approved:
            rep.warn(sid, f"{b} is an ABB box in an approved SA: an open technology choice",
                     "abb_box")

    # 5. composition
    check_composition(ws, doc, rep, sid)
    return stats


# ---------------------------------------------------------------------- main

def emit(rep, summary, as_json, extra=None):
    """One summary line, then one line per error and warning; or the same as JSON."""
    if as_json:
        print(json.dumps({"summary": summary, "findings": rep.findings, "errors": rep.errors,
                          "warnings": rep.warnings, **(extra or {})}, indent=2))
    else:
        print(f"{summary}: {rep.errors} error(s), {rep.warnings} warning(s)")
        for f in rep.findings:
            print(f"  {f['level']:<5}  {f['subject']}: {f['message']}  [{f['code']}]")
    return 1 if rep.errors else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="conformance.py", description=__doc__.split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("document", nargs="?", help="a solution architecture's index.md")
    ap.add_argument("--all", action="store_true", help="every SA in the register")
    ap.add_argument("--rules-only", metavar="INDEX_MD",
                    help="run the composition rules (rule 5) on any pattern document")
    ap.add_argument("--json", action="store_true", help="findings as JSON")
    a = ap.parse_args(argv)
    if sum(bool(x) for x in (a.document, a.all, a.rules_only)) != 1:
        ap.print_usage(sys.stderr)
        print("conformance.py: name one SA document, --all, or --rules-only DOCUMENT", file=sys.stderr)
        return 2
    try:
        ws = Workspace(os.getcwd())
        rep = Report()
        if a.rules_only:
            if not os.path.isfile(a.rules_only):
                raise register.UsageError(f"{a.rules_only} does not exist")
            d = Doc(a.rules_only)
            check_composition(ws, d, rep)
            return emit(rep, f"{a.rules_only}: composition of {d.id or '(no id)'} ({d.kind or '?'})",
                        a.json)
        if a.all:
            if not ws.register:
                raise register.UsageError("no register is bound under [suite.pattern], so there is "
                                          "no list of solution architectures")
            results = {}
            for pid in ws.solution_architectures():
                d = ws.doc(pid)
                if d is None:
                    rep.error(pid, f"{pid} is in the register but resolves to no document",
                              "sa_missing")
                    continue
                results[pid] = check_sa(ws, d, rep)
            return emit(rep, f"{len(results)} solution architecture(s) checked", a.json,
                        {"checked": results})
        if not os.path.isfile(a.document):
            raise register.UsageError(f"{a.document} does not exist")
        d = Doc(a.document)
        s = check_sa(ws, d, rep)
        return emit(rep, f"{a.document} ({d.id or 'no id'}): {s['controls']} effective control(s), "
                         f"{s['rows']} conformance row(s), {s['boxes']} box(es)", a.json,
                    {"stats": s})
    except register.UsageError as ex:
        print(f"error: {ex}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
