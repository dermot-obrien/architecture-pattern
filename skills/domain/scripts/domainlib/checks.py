# SPDX-License-Identifier: Apache-2.0
"""Rules a domain tree is held to (references/standard-domain.md, Rules)."""
from __future__ import annotations

from dataclasses import dataclass

from . import render as rd

# Default severities. A repository tightens or relaxes any of them under
# [suite.domain.rules], as the model skill's [rules] does for its own.
RULES = {
    "domain_unaligned": "error",          # a document declares a domain the tree does not have
    "domain_parent_mismatch": "error",    # a document's declared parent is not its capability's parent
    "domain_realises_mismatch": "error",  # a document's declared capability is not the one its id names
    "abb_owned_twice": "error",           # a block owned by more than one domain
    "abb_unowned": "warn",                # a catalogued block owned by no domain
    "abb_area_drift": "warn",             # the block catalogue's area differs from the owning domain's
    "consumed_without_port": "info",      # a consumed block that no port of its owner exposes
    "port_part_missing": "error",         # a port whose part the domain does not own
    "port_consumer_unknown": "warn",      # a port consumer that is not a domain
    "port_unconsumed": "warn",            # a provided port with no consumer
    "cross_child_without_port": "warn",   # a connection across child domains with no port behind it
    "connection_endpoint_unknown": "error",  # a connection endpoint that is not a box of the domain
    "domain_empty": "info",               # a leaf domain that owns nothing
    "block_missing": "warn",              # a generated block the document has no markers for
    "document_stale": "error",            # generated content behind the registers (check only)
}


@dataclass
class Finding:
    rule: str
    severity: str
    message: str
    where: str = ""

    def __str__(self):
        w = f" [{self.where}]" if self.where else ""
        return f"  {self.severity:<5} {self.rule}: {self.message}{w}"

    def to_dict(self):
        return {"rule": self.rule, "severity": self.severity, "message": self.message,
                "where": self.where}


def severities(dcfg_raw: dict) -> dict:
    out = dict(RULES)
    out.update({k: str(v) for k, v in ((dcfg_raw or {}).get("rules") or {}).items()})
    return out


def check(tree, sev: dict, only=None) -> list:
    out = []

    def add(rule, msg, where=""):
        s = sev.get(rule, "warn")
        if s != "off":
            out.append(Finding(rule, s, msg, where))

    scope = set(only) if only else None

    def wanted(did):
        return scope is None or any(tree.within(did, x) for x in scope)

    for did, p in tree.unknown_docs:
        add("domain_unaligned", f"{did} is declared by a document but realises no capability in "
                                f"the bound catalogues", p)
    for d in tree.domains.values():
        if not d.authored or not wanted(d.id):
            continue
        dm = d.authored.meta.get("domain") if isinstance(d.authored.meta, dict) else None
        dm = dm if isinstance(dm, dict) else {}
        if dm.get("id") and dm["id"] != d.id:
            add("domain_unaligned", f"the document at {d.id}'s place declares {dm['id']}", d.doc)
        if dm.get("realises") and dm["realises"] != d.capability.id:
            add("domain_realises_mismatch",
                f"{d.id} declares realises {dm['realises']}, but its capability is {d.capability.id}", d.doc)
        if "parent" in dm and (dm.get("parent") or "") != d.parent:
            add("domain_parent_mismatch",
                f"{d.id} declares parent {dm.get('parent') or 'none'}, but its capability's "
                f"parent makes it {d.parent or 'none'}", d.doc)

    if scope is None:
        for bid, owners in sorted(tree.owners.items()):
            if len(owners) > 1:
                add("abb_owned_twice", f"{bid} is owned by {', '.join(owners)}; a building block "
                                       f"belongs to exactly one domain")
        owned_any = set(tree.owners)
        realising = {sb for dd in tree.domains.values() for sb in dd.realising}
        for bid, b in sorted(tree.blocks.items()):
            if bid not in owned_any and bid not in realising and not b.realises:
                add("abb_unowned", f"{bid} {b.name} is owned by no domain: no capability lists it "
                                   f"as {'/'.join(tree.dcfg.realisation.owned)}")
        areas = {}
        top = [x for x in tree.domains.values() if not x.parent]
        for t in top:
            areas[t.id] = t.name
        for bid, owners in sorted(tree.owners.items()):
            b = tree.blocks.get(bid)
            if not b or not b.area:
                continue
            o = owners[0]
            root = ([o] + tree.ancestors(o))[-1]
            if b.area.strip().lower() != areas.get(root, "").strip().lower():
                add("abb_area_drift", f"{bid} is catalogued under '{b.area}' but owned by {o}, in "
                                      f"{root} {areas.get(root, '')}")

    exposed = {}
    for d in tree.domains.values():
        for p in d.ports:
            exposed.setdefault(p.domain, set()).add(p.part)
    for d in tree.domains.values():
        if not wanted(d.id):
            continue
        if not d.children and not d.owned_direct:
            add("domain_empty", f"{d.id} {d.name} owns no building block", d.doc)
        for p in d.ports:
            if p.part and p.part not in d.owned and not tree.cfg.is_local(p.part):
                add("port_part_missing", f"{p.id} is provided by {p.part}, which {d.id} does not own", d.doc)
            if not p.consumers:
                add("port_unconsumed", f"{p.id} {p.name} names no consumer", d.doc)
            for x in p.consumers:
                if x not in tree.domains:
                    add("port_consumer_unknown", f"{p.id} names consumer '{x}', which is not a domain "
                                                 f"(write it as an actor if it is outside the tree)", d.doc)
        if d.authored:
            boxes = {r[0] for r in rd.block_rows(tree, d)} | {b[0] for b in d.authored.blocks}
            for c in d.authored.connections:
                for end in (c.consumer, c.provider):
                    if end not in boxes:
                        add("connection_endpoint_unknown",
                            f"{c.id or 'a connection'} names {end}, which is not a box of {d.id}", d.doc)
                if d.children:
                    a, b = rd.group_of(tree, d, c.consumer, "owned"), rd.group_of(tree, d, c.provider, "owned")
                    if a != b and a in tree.domains and b in tree.domains and a != d.id and b != d.id:
                        prov = tree.domains[b]
                        ok = any(p.part == c.provider and any(tree.within(tree.resolve(x) or "~", a)
                                                             for x in p.consumers)
                                 for p, _v in prov.provided)
                        if not ok:
                            add("cross_child_without_port",
                                f"{c.id or 'a connection'} crosses from {a} to {b}; {b} provides no port "
                                f"on {c.provider} that {a} consumes", d.doc)
        for bid in d.consumed_direct:
            o = tree.owner_of(bid)
            if o and bid not in exposed.get(o, set()):
                add("consumed_without_port", f"{d.id} consumes {bid}, but {o} provides no port on it")
        if d.doc:
            present = set(d.authored.blocks_present)
            for name in ("domains", "building-blocks", "ports-required"):
                if name not in present:
                    add("block_missing", f"{d.id}'s document has no domain:{name} markers, so it "
                                         f"cannot be kept in step", d.doc)
    order = {"error": 0, "warn": 1, "info": 2}
    out.sort(key=lambda f: (order.get(f.severity, 3), f.rule, f.message))
    return out


def worst(findings) -> str:
    for s in ("error", "warn", "info"):
        if any(f.severity == s for f in findings):
            return s
    return "ok"
