#!/usr/bin/env python3
"""Integrity check: every port a reference or solution architecture uses is present in the
building block it names.

For every ABB or SBB end of a connection in a pattern's Connections table:

  error  the port is blank, though the table has a column for it (write \u2014 where the connection
         builds, publishes, administers or hosts the block rather than calling it: those are not
         runtime ports)
  error  the port is not declared in the block's Ports (or Integration Points) table
  error  the block has no document
  error  the same block port is used as provided on one line and required on another
  warn   a port declared provided is used as required, or the reverse
  warn   an SBB port has no ABB port mapping, though its table has an ABB port column

A connection's consumer end uses a required port and its provider end a provided one. Local and
external ends (`01 User`) have no catalogued ports and are not checked. A Connections table
with no Consumer Port or Provider Port column is an error. A reference architecture renumbered
from an architecture pattern (an AP-NNN in the register's former_ids) was technology-agnostic and
did not have to name ports, so its findings are warnings marked "former AP-NNN" until it does.

In scope: every Markdown document in a reference architecture folder (RA-NNN, at any depth
below the bound pattern roots, outside archive, dist and basis folders) that is the folder's
index.md or declares a model diagram; with --solutions, solution architecture folders (SA-NNN)
too, where a Connections table without port columns is a warning, since the solution
architecture template has none. The building blocks are found under
[suite.architecture] abbDir and sbbDir, and under the folders of the bound catalogues.

  python <skills>/pattern/scripts/ports.py [--solutions] [--tier N] [--json] [--quiet] [--verbose] [paths...]

--tier N checks only documents of tier N or better (front matter `tier`; none means 3).
Paths limit the check to those documents or folders. Exit 1 on an error.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import conformance  # noqa: E402
import register  # noqa: E402

BLOCK_RE = re.compile(r"^(ABB|SBB)-\d{3}")
PORT_RE = re.compile(r"^[IP]\d+$")
FOLDER_RE = re.compile(r"^(RA|SA)-\d{3}(?:-|$)")
RA_FOLDER_RE = re.compile(r"^RA-\d{3}(?:-|$)")
# Ports are shown to readers as "integration points"; both wordings are read.
PORT_SECTION_RE = re.compile(r"^##\s+(?:\d+(?:\.\d+)*\s+)?(Ports?|Interfaces?|Integration points?)\b", re.I)
PORT_WORD = r"(?:port|integration point)"
SKIP_SUBSECTION_RE = re.compile(r"former|mapping|dependen|coverage", re.I)
CONNECTION_SECTION_RE = re.compile(r"^#{2,3}\s+(Connections|Interfaces)\s*$")
SKIP_DIRS = {"archive", "dist", "basis", "node_modules", ".git"}
BLANK = {"", "-", "\u2014", "\u2013", "n/a", "none"}
# Written deliberately, these say the end has no runtime port: the block is built, published,
# administered or hosted through the connection rather than called through it.
NO_PORT = {"\u2014", "\u2013", "-", "n/a", "none"}
DIRECTION = {"offered": "provided", "needed": "required", "in": "provided", "out": "required"}


def clean(cell: str) -> str:
    return cell.strip().replace("**", "").replace("`", "").strip()


def first_token(cell: str) -> str:
    c = clean(cell)
    return c.split()[0] if c else ""


def split_row(line: str) -> list:
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip() for c in s.split("|")]


def tables(lines):
    """(header, rows) for every pipe table in lines."""
    i = 0
    while i < len(lines):
        if lines[i].lstrip().startswith("|") and i + 1 < len(lines) and re.match(r"^\s*\|?\s*:?-{2,}", lines[i + 1]):
            header, rows, j = split_row(lines[i]), [], i + 2
            while j < len(lines) and lines[j].lstrip().startswith("|"):
                rows.append(split_row(lines[j]))
                j += 1
            yield header, rows
            i = j
        else:
            i += 1


def split_front_matter(text: str):
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end != -1:
            return text[3:end], text[end + 4:]
    return "", text


def read(path):
    with open(path, encoding="utf-8-sig", errors="replace") as fh:
        return fh.read()


def tier_of(front_matter: str) -> int:
    m = re.search(r"(?m)^tier:\s*\"?([123])\"?\s*(?:#.*)?$", front_matter)
    return int(m.group(1)) if m else 3


# ------------------------------------------------------------------ building blocks

class Block:
    def __init__(self, bid, path):
        self.id, self.path = bid, path
        self.ports = {}
        self.has_abb_column = False


def block_docs(ws) -> dict:
    """{ABB-NNN or SBB-NNN: index.md} under the bound block folders and catalogue folders."""
    raw = {}
    if ws.binding_file:
        with open(ws.binding_file, "rb") as fh:
            raw = conformance.tomllib.load(fh)
    arch = ((raw.get("suite") or {}).get("architecture") or {})
    roots = [register.bound(ws.binding_file, arch.get(k)) for k in ("abbDir", "sbbDir") if arch.get(k)]
    for cat in raw.get("catalogues") or []:
        if cat.get("path"):
            roots.append(os.path.dirname(register.bound(ws.binding_file, cat["path"])))
    docs = {}
    for root in roots:
        if not root or not os.path.isdir(root):
            continue
        for d, dirs, files in os.walk(root):
            dirs[:] = sorted(x for x in dirs if x not in SKIP_DIRS and not x.startswith("."))
            m = BLOCK_RE.match(os.path.basename(d))
            if m and "index.md" in files:
                docs.setdefault(m.group(0), os.path.join(d, "index.md"))
    return docs


def parse_block(bid, path) -> Block:
    block = Block(bid, path)
    _fm, body = split_front_matter(read(path))
    sections, current, skipping = [], None, False
    for line in body.splitlines():
        if line.startswith("## "):
            current = [] if PORT_SECTION_RE.match(line) else None
            if current is not None:
                sections.append(current)
            skipping = False
            continue
        if line.startswith("### ") and current is not None:
            skipping = bool(SKIP_SUBSECTION_RE.search(line))
            continue
        if current is not None and not skipping:
            current.append(line)
    for sec in sections:
        for header, rows in tables(sec):
            hl = [h.lower() for h in header]
            abb_col = next((k for k, h in enumerate(hl) if re.search(rf"abb(-\d{{3}})? {PORT_WORD}", h)), None)
            dir_col = next((k for k, h in enumerate(hl) if h == "direction"), None)
            found = False
            for r in rows:
                pid = clean(r[0]) if r else ""
                if not PORT_RE.match(pid):
                    continue
                found = True
                direction = clean(r[dir_col]).lower() if dir_col is not None and dir_col < len(r) else ""
                abb = clean(r[abb_col]) if abb_col is not None and abb_col < len(r) else None
                block.ports.setdefault(pid, {"direction": DIRECTION.get(direction, direction), "abb": abb,
                                             "desc": " | ".join(clean(c) for k, c in enumerate(r[1:], 1) if k != abb_col)})
            if found and abb_col is not None:
                block.has_abb_column = True
    return block


# ------------------------------------------------------------------- patterns

def pattern_docs(ws, limit=None, solutions=False) -> list:
    """Every RA document in scope, and with `solutions` every SA document too, as paths."""
    folder_re = FOLDER_RE if solutions else RA_FOLDER_RE
    out = []
    for root in ws.roots:
        for d, dirs, files in os.walk(root):
            dirs[:] = sorted(x for x in dirs if x not in SKIP_DIRS and not x.startswith("."))
            inside = next((p for p in reversed(os.path.relpath(d, root).split(os.sep)) if folder_re.match(p)), None)
            if not inside:
                continue
            for f in sorted(files):
                if not f.endswith(".md"):
                    continue
                path = os.path.join(d, f)
                fm, _ = split_front_matter(read(path))
                if (f == "index.md" and folder_re.match(os.path.basename(d))) or re.search(r"(?m)^\s+diagram:\s*\S", fm):
                    out.append(os.path.abspath(path))
    out = sorted(set(out))
    if limit:
        keep = [os.path.abspath(p) for p in limit]
        out = [p for p in out if any(p == k or p.startswith(k.rstrip(os.sep) + os.sep) for k in keep)]
    return out


def connections_table(body: str):
    lines = body.splitlines()
    for i, line in enumerate(lines):
        if CONNECTION_SECTION_RE.match(line):
            rest = []
            for l2 in lines[i + 1:]:
                if l2.startswith("#"):
                    break
                rest.append(l2)
            for header, rows in tables(rest):
                if any(clean(h).lower() == "consumer" for h in header):
                    return header, rows
    return None


def former_aps(ws) -> dict:
    """{document path: AP-NNN} for each pattern renumbered from an architecture pattern."""
    out = {}
    reg = ws.register
    if not reg or "former_ids" not in reg.col:
        return out
    for row in reg.rows:
        aps = re.findall(r"AP-\d{3}", reg.get(row, "former_ids") or "")
        doc = reg.resolve(reg.get(row, "path")) if aps else ""
        if doc:
            out[os.path.abspath(doc)] = aps[0]
    return out


def check(ws, docs, base) -> dict:
    found_docs = block_docs(ws)
    blocks = {}

    def block(bid):
        if bid not in blocks and bid in found_docs:
            blocks[bid] = parse_block(bid, found_docs[bid])
        return blocks.get(bid)

    findings, usage, checked, skipped, ends = [], defaultdict(lambda: defaultdict(list)), [], [], 0
    rel = lambda p: os.path.relpath(p, base).replace(os.sep, "/")

    def add(level, doc, where, message, code):
        findings.append({"level": level, "document": rel(doc) if doc else "", "where": where,
                         "message": message, "code": code})

    for doc in docs:
        _fm, body = split_front_matter(read(doc))
        table = connections_table(body)
        if table is None:
            skipped.append(rel(doc))
            continue
        header, rows = table
        hl = [re.sub(r"\bintegration point$", "port", clean(h).lower()) for h in header]
        col = {n: hl.index(n) if n in hl else None for n in ("consumer", "provider", "consumer port", "provider port")}
        missing = [n for n in ("consumer port", "provider port") if col[n] is None]
        if missing:
            # A solution architecture's template has no port columns, so their absence is a gap,
            # not a defect; a reference architecture must name the ports its connections use.
            sa = any(re.match(r"^SA-\d{3}", part) for part in rel(doc).split("/"))
            add("warn" if sa else "error", doc, "Connections", "the table has no " + " or ".join(
                n.replace(" port", " integration point").capitalize() for n in missing) + " column", "port_column")
        checked.append(rel(doc))
        for r in rows:
            cid = first_token(r[0]) if r else ""
            for end, role in (("consumer", "required"), ("provider", "provided")):
                ci, pi = col[end], col[f"{end} port"]
                if ci is None or ci >= len(r):
                    continue
                m = BLOCK_RE.match(clean(r[ci]))
                if not m:
                    continue
                ends += 1
                bid, where = m.group(0), f"{cid} {end}"
                port = first_token(r[pi]) if pi is not None and pi < len(r) else ""
                if port.lower() in BLANK:
                    if pi is not None and port.lower() not in NO_PORT:
                        add("error", doc, where, f"{bid} has no port; name one, or write \u2014 where the "
                            f"connection builds, publishes, administers or hosts the block rather than calls it",
                            "port_blank")
                    continue
                b = block(bid)
                if b is None:
                    add("error", doc, where, f"{bid} has no document", "block_missing")
                    continue
                if port not in b.ports:
                    add("error", doc, where, f"{bid} {port} is not a port of {bid} ({rel(b.path)}); "
                        f"it declares {', '.join(b.ports) or 'none'}", "port_undeclared")
                    continue
                usage[(bid, port)][role].append(f"{rel(doc)} {cid}")
                info = b.ports[port]
                if info["direction"] in ("provided", "required") and info["direction"] != role:
                    add("warn", doc, where, f"{bid} {port} is declared {info['direction']} but used as {role}",
                        "port_direction")
                if bid.startswith("SBB") and b.has_abb_column and (info["abb"] or "").lower() in BLANK:
                    add("warn", doc, where, f"{bid} {port} has no ABB port mapping", "port_unmapped")

    for (bid, port), roles in sorted(usage.items()):
        if len(roles) > 1:
            add("error", None, f"{bid} {port}", "used in both directions: " + "; ".join(
                f"{role} in {', '.join(sorted(set(w)))}" for role, w in sorted(roles.items())), "port_both_ways")

    aps = {rel(p): a for p, a in former_aps(ws).items()}
    for f in findings:
        if f["level"] == "error" and f["document"] in aps:
            f["level"], f["message"] = "warn", f"(former {aps[f['document']]}, ports not yet added) {f['message']}"
    return {"checked": checked, "skipped": skipped, "ends": ends, "findings": findings, "blocks": blocks}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("paths", nargs="*", help="documents or folders to check (default: all in scope)")
    ap.add_argument("--solutions", action="store_true", help="check solution architectures as well")
    ap.add_argument("--tier", type=int, choices=(1, 2, 3), help="check only documents of this tier or better")
    ap.add_argument("--json", action="store_true", help="print the findings as JSON")
    ap.add_argument("--quiet", "-q", action="store_true", help="print only the summary line")
    ap.add_argument("--verbose", "-v", action="store_true", help="list the ports of each block with an undeclared port")
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    start = os.getcwd()
    try:
        ws = conformance.Workspace(start)
    except register.UsageError as ex:
        print(f"ports: {ex}", file=sys.stderr)
        return 2
    base = register.repo_root(ws.binding_file, start) if ws.binding_file else start
    docs = pattern_docs(ws, args.paths, args.solutions)
    if args.tier:
        docs = [d for d in docs if tier_of(split_front_matter(read(d))[0]) <= args.tier]
    result = check(ws, docs, base)
    errors = [f for f in result["findings"] if f["level"] == "error"]
    warns = [f for f in result["findings"] if f["level"] == "warn"]
    if args.json:
        print(json.dumps({k: v for k, v in result.items() if k != "blocks"}, indent=2))
    elif not args.quiet:
        for f in sorted(warns, key=lambda f: (f["document"], f["where"])) + sorted(errors, key=lambda f: (f["document"], f["where"])):
            print(f"  {f['level']:5}  {f['document']} {f['where']}: {f['message']}  [{f['code']}]".replace("   ", "  ", 1))
        if args.verbose:
            for bid in sorted({f["message"].split()[0] for f in errors if f["code"] == "port_undeclared"}):
                b = result["blocks"].get(bid)
                if b:
                    print(f"\n{bid} ({os.path.relpath(b.path, base)})")
                    for pid, info in b.ports.items():
                        print(f"  {pid:4} {info['desc'][:150]}")
    scope = f"tier {args.tier} or better, " if args.tier else ""
    print(f"ports: {scope}{len(result['checked'])} document(s) checked, {len(result['skipped'])} without Connections, "
          f"{result['ends']} building-block ends, {len(errors)} error(s), {len(warns)} warning(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
