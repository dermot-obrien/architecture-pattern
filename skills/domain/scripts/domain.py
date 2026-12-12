#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Domains: the technology view of a capability, as a composable model.

    python <skill>/scripts/domain.py doctor
    python <skill>/scripts/domain.py tree [ID] [--json] [--depth N]
    python <skill>/scripts/domain.py scaffold ID... [--scope SCOPE] [--author NAME]
    python <skill>/scripts/domain.py build [ID...] [--check]
    python <skill>/scripts/domain.py views ID... [--render]
    python <skill>/scripts/domain.py check [ID...] [--json] [--strict]
    python <skill>/scripts/domain.py register [--check]

Run from the workspace root, or anywhere beneath it: the binding file is found upward.
Exit codes: 0 ok, 1 findings at error (or stale with --check), 2 usage or binding error.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from domainlib import env  # noqa: E402

TEMPLATE = os.path.join(env.SKILL_DIR, "assets", "templates", "domain.md")


def _load(a):
    cfg, dcfg = env.load(near=os.getcwd(), path=a.config)
    from domainlib import tree as tr
    return cfg, dcfg, tr.build(cfg, dcfg)


def _targets(tree, ids, documented=True):
    if ids:
        out = []
        for i in ids:
            did = tree.resolve(i)
            if not did:
                raise SystemExit(f"  ! {i} is neither a domain nor a capability in the bound catalogues")
            out.append(did)
        return out
    return [d for d in tree.order if (tree.domains[d].doc or not documented)]


def cmd_doctor(a):
    cfg, dcfg, tree = _load(a)
    from domainlib import checks
    print(f"  binding file : {dcfg.source}")
    print(f"  domain dir   : {dcfg.resolve(dcfg.dir)}")
    print(f"  id format    : {dcfg.id_format}")
    for lv in dcfg.levels:
        n = sum(1 for c in tree.caps.values() if c.scope == lv.scope)
        pages = sum(1 for c in tree.caps.values() if c.scope == lv.scope and c.page)
        print(f"  level        : {lv.scope:<18} {n:>4} capabilities, {pages} with a page  "
              f"({dcfg.resolve(lv.catalogue)})")
    print(f"  blocks       : {len(tree.blocks)} catalogued, {len(tree.owners)} owned by a domain")
    docs = [d for d in tree.domains.values() if d.doc]
    print(f"  domains      : {len(tree.domains)} ({len(docs)} authored, "
          f"{len(tree.domains) - len(docs)} implicit)")
    findings = checks.check(tree, checks.severities((cfg.suite or {}).get("domain")))
    by = {}
    for f in findings:
        by.setdefault((f.severity, f.rule), 0)
        by[(f.severity, f.rule)] += 1
    for (s, r), n in sorted(by.items()):
        print(f"  finding      : {s:<5} {r} x{n}")
    print(f"  result       : {checks.worst(findings)}")
    return 1 if any(f.severity == "error" for f in findings) else 0


def _tree_json(tree, did, depth, level=0):
    d = tree.domains[did]
    node = {"id": d.id, "name": d.name, "scope": d.scope, "realises": d.capability.id,
            "parent": d.parent or None, "document": d.doc or None,
            "owned": d.owned, "consumed": d.consumed,
            "provided": [p.id for p, _v in d.provided], "required": [p.id for p, _x in d.required]}
    if depth is None or level < depth:
        node["children"] = [_tree_json(tree, c, depth, level + 1) for c in d.children]
    return node


def cmd_tree(a):
    _cfg, _dcfg, tree = _load(a)
    roots = _targets(tree, a.id, documented=False) if a.id else [d for d in tree.order
                                                               if not tree.domains[d].parent]
    if a.json:
        print(json.dumps([_tree_json(tree, r, a.depth) for r in roots], indent=2))
        return 0

    def show(did, level):
        d = tree.domains[did]
        mark = "doc" if d.doc else "   "
        print(f"  {'  ' * level}{d.id:<14} [{mark}] {d.name}  owns {len(d.owned)}, consumes "
              f"{len(d.consumed)}, ports {len(d.provided)} out / {len(d.required)} in")
        if a.depth is None or level < a.depth:
            for c in d.children:
                show(c, level + 1)
    for r in roots:
        show(r, 0)
    return 0


def _fill(template: str, values: dict) -> str:
    for k, v in values.items():
        template = template.replace("{" + k + "}", v)
    return template


def cmd_scaffold(a):
    cfg, dcfg, tree = _load(a)
    ids = list(a.id or [])
    if a.scope:
        ids += [d for d in tree.order if tree.domains[d].scope == a.scope]
    if not ids:
        raise SystemExit("  ! name domains or capabilities to scaffold, or --scope")
    template_path = a.template or TEMPLATE
    with open(template_path, encoding="utf-8") as fh:
        template = fh.read()
    made = 0
    for did in _targets(tree, ids, documented=False):
        d = tree.domains[did]
        if d.doc:
            print(f"  = {d.id}: {os.path.relpath(d.doc)} exists, left as it is")
            continue
        path = os.path.join(d.folder, "index.md")
        text = _fill(template, {"id": d.id, "name": d.name, "capability": d.capability.id,
                                "scope": d.scope, "parent": d.parent,
                                "date": dt.date.today().isoformat(),
                                "author": a.author or ""})
        os.makedirs(d.folder, exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        print(f"  + {d.id}: {os.path.relpath(path)}")
        made += 1
    if made:
        print("  Run `domain.py build` to fill the generated blocks.")
    return 0


def _built_text(tree, d):
    from domainlib import document as doc, render as rd
    with open(d.doc, encoding="utf-8-sig") as fh:
        text = fh.read()
    missing = []
    for name, content in rd.blocks_for(tree, d).items():
        text, found = doc.replace_block(text, name, content)
        if not found:
            missing.append(name)
    text = doc.set_keys(text, rd.front_matter_keys(tree, d))
    return text, missing


def cmd_build(a):
    _cfg, _dcfg, tree = _load(a)
    from domainlib import document as doc
    stale = 0
    targets = _targets(tree, a.id)
    for did in targets:
        d = tree.domains[did]
        if not d.doc:
            print(f"  - {d.id}: implicit (no document); `scaffold {d.id}` to author one")
            continue
        text, missing = _built_text(tree, d)
        with open(d.doc, encoding="utf-8-sig") as fh:
            current = fh.read()
        if text == current:
            print(f"  = {d.id}: up to date")
            continue
        stale += 1
        if a.check:
            print(f"  ! {d.id}: {os.path.relpath(d.doc)} is behind the registers; run `domain.py build {d.id}`")
        else:
            doc.write_if_changed(d.doc, text)
            print(f"  ~ {d.id}: {os.path.relpath(d.doc)}")
        for m in missing:
            print(f"    note: no domain:{m} markers; that block was not written")
    if not targets:
        print("  no authored domain documents; `scaffold` one first")
    return 1 if (a.check and stale) else 0


def cmd_views(a):
    cfg, dcfg, tree = _load(a)
    from domainlib import views
    model_cli = env.find_skill("model", "bin/model.py")
    rc = 0
    for did in _targets(tree, a.id):
        d = tree.domains[did]
        if not d.doc:
            print(f"  - {d.id}: implicit; views are drawn for authored domains")
            continue
        base = os.path.dirname(d.doc)
        s, how = views.structure(tree, d, cfg, os.path.join(base, dcfg.diagram), relayout=a.relayout)
        c = views.context(tree, d, os.path.join(base, dcfg.context_diagram))
        print(f"  ~ {d.id}: {os.path.relpath(s)} ({how}), {os.path.relpath(c)}")
        if a.render:
            for src, svg, layers in ((s, "structure.svg", ["Structure", "Domains"]),
                                     (c, "context.svg", None)):
                ok, msg = views.render(model_cli, src, os.path.join(base, svg), layers)
                print(f"    {'rendered' if ok else 'not rendered'} {svg}" + ("" if ok else f": {msg[-300:]}"))
                rc = rc or (0 if ok else 1)
    return rc


def cmd_check(a):
    cfg, dcfg, tree = _load(a)
    from domainlib import checks, document as doc
    only = _targets(tree, a.id, documented=False) if a.id else None
    findings = checks.check(tree, checks.severities((cfg.suite or {}).get("domain")), only)
    for did in (only or [x for x in tree.order if tree.domains[x].doc]):
        d = tree.domains[did]
        if not d.doc:
            continue
        text, _m = _built_text(tree, d)
        with open(d.doc, encoding="utf-8-sig") as fh:
            if fh.read() != text:
                findings.append(checks.Finding("document_stale", "error",
                                               f"{d.id}'s generated blocks are behind the registers; "
                                               f"run `domain.py build {d.id}`", d.doc))
    if a.json:
        print(json.dumps([f.to_dict() for f in findings], indent=2))
    else:
        for f in findings:
            if f.severity != "info" or a.verbose:
                print(str(f))
        n = {s: sum(1 for f in findings if f.severity == s) for s in ("error", "warn", "info")}
        print(f"  {n['error']} errors, {n['warn']} warnings, {n['info']} notes"
              + ("" if a.verbose else " (notes shown with -v)"))
    bad = any(f.severity == "error" for f in findings) or (a.strict and any(f.severity == "warn" for f in findings))
    return 1 if bad else 0


REGISTER_COLUMNS = ("id", "name", "scope", "realises", "parent", "children", "owned", "consumed",
                    "provided_ports", "required_ports", "document")


def _register_text(tree, dcfg):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(REGISTER_COLUMNS)
    base = os.path.dirname(dcfg.resolve(dcfg.register))
    for did in tree.order:
        d = tree.domains[did]
        w.writerow([d.id, d.name, d.scope, d.capability.id, d.parent, "|".join(d.children),
                    "|".join(d.owned), "|".join(d.consumed),
                    "|".join(p.id for p, _v in d.provided), "|".join(p.id for p, _x in d.required),
                    os.path.relpath(d.doc, base).replace(os.sep, "/") if d.doc else ""])
    return buf.getvalue()


def cmd_register(a):
    _cfg, dcfg, tree = _load(a)
    if not dcfg.register:
        raise SystemExit("  ! [suite.domain] register is not bound")
    path = dcfg.resolve(dcfg.register)
    text = _register_text(tree, dcfg)
    try:
        with open(path, encoding="utf-8-sig") as fh:
            current = fh.read()
    except OSError:
        current = None
    if current == text:
        print(f"  = {os.path.relpath(path)} up to date")
        return 0
    if a.check:
        print(f"  ! {os.path.relpath(path)} is behind the tree; run `domain.py register`")
        return 1
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    print(f"  ~ {os.path.relpath(path)} ({len(tree.domains)} domains)")
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="domain.py", description=__doc__.split("\n\n")[0])
    p.add_argument("--config", help="the binding file (default: found upward)")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("doctor", help="the binding, the tree's size and a summary of the findings")
    t = sub.add_parser("tree", help="the domain tree, with what each owns, consumes and exposes")
    t.add_argument("id", nargs="*")
    t.add_argument("--json", action="store_true")
    t.add_argument("--depth", type=int)
    s = sub.add_parser("scaffold", help="create a domain document from the template")
    s.add_argument("id", nargs="*")
    s.add_argument("--scope", help="every domain at this scope, e.g. capability-area")
    s.add_argument("--author", default="")
    s.add_argument("--template")
    b = sub.add_parser("build", help="rewrite the generated blocks and front matter of domain documents")
    b.add_argument("id", nargs="*")
    b.add_argument("--check", action="store_true", help="report stale documents without writing")
    v = sub.add_parser("views", help="write domain.drawio and context.drawio, and render them")
    v.add_argument("id", nargs="*")
    v.add_argument("--render", action="store_true", help="render structure.svg and context.svg")
    v.add_argument("--relayout", action="store_true",
                   help="lay domain.drawio out afresh instead of syncing the arrangement it has")
    c = sub.add_parser("check", help="hold the tree and its documents to the domain rules")
    c.add_argument("id", nargs="*")
    c.add_argument("--json", action="store_true")
    c.add_argument("--strict", action="store_true", help="fail on warnings too")
    c.add_argument("-v", "--verbose", action="store_true", help="show notes too")
    r = sub.add_parser("register", help="write the domain register, implicit domains included")
    r.add_argument("--check", action="store_true")
    a = p.parse_args(argv)
    try:
        return {"doctor": cmd_doctor, "tree": cmd_tree, "scaffold": cmd_scaffold, "build": cmd_build,
                "views": cmd_views, "check": cmd_check, "register": cmd_register}[a.cmd](a)
    except env.BindingError as ex:
        print(ex.code if isinstance(ex.code, str) else ex, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
