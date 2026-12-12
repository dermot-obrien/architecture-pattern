# SPDX-License-Identifier: Apache-2.0
"""The domain tree: one domain per capability, composed as the capabilities are.

Derivation rules (references/standard-domain.md, Composition):

    owned(D)     = owned directly by D's capability  U  owned(C) for every child C
    consumed(D)  = (consumed directly  U  consumed(C) for every child C)  -  owned(D)
    provided(D)  = ports authored on D  U  { p in provided(C) | some consumer of p lies outside D }
    required(D)  = { p authored on E | E outside D, some consumer of p lies within D }
    contains(D)  = D's child domains
    consumes(D)  = the domains owning consumed(D), and those providing required(D)

A parent exposes only what is used from outside it (a UML delegation connector), and a
required port is never authored, so the two sides of an interface cannot disagree.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field

from . import catalogue as cat
from . import document as doc


@dataclass
class Domain:
    id: str
    capability: cat.Capability
    parent: str = ""
    children: list = field(default_factory=list)
    folder: str = ""
    doc: str = ""
    authored: doc.Authored = None
    owned_direct: list = field(default_factory=list)
    consumed_direct: list = field(default_factory=list)
    realising: dict = field(default_factory=dict)        # SBB -> ABB it realises, owned here
    owned: list = field(default_factory=list)
    consumed: list = field(default_factory=list)
    provided: list = field(default_factory=list)          # (Port, via child id or "")
    required: list = field(default_factory=list)          # (Port, consumer domain within this one)
    connections: list = field(default_factory=list)       # authored here and in descendants

    @property
    def scope(self) -> str:
        return self.capability.scope

    @property
    def name(self) -> str:
        return self.capability.name

    @property
    def label(self) -> str:
        return f"{self.id} {self.name}"

    @property
    def ports(self) -> list:
        return self.authored.ports if self.authored else []


@dataclass
class Tree:
    cfg: object
    dcfg: object
    caps: dict
    blocks: dict
    domains: dict
    order: list
    by_capability: dict
    owners: dict            # block id -> [domain ids owning it directly]
    unknown_docs: list = field(default_factory=list)

    def within(self, x: str, d: str) -> bool:
        """Whether domain x is d or lies beneath it."""
        while x:
            if x == d:
                return True
            x = self.domains[x].parent if x in self.domains else ""
        return False

    def ancestors(self, d: str) -> list:
        out, x = [], self.domains[d].parent
        while x:
            out.append(x)
            x = self.domains[x].parent
        return out

    def child_towards(self, d: str, x: str) -> str:
        """The child of d on the path down to x, or "" when x is d or not beneath it."""
        while x and x in self.domains:
            if self.domains[x].parent == d:
                return x
            x = self.domains[x].parent
        return ""

    def resolve(self, token: str) -> str:
        token = (token or "").strip()
        if token in self.domains:
            return token
        if token in self.by_capability:
            return self.by_capability[token]
        return ""

    def owner_of(self, block: str, near: str = "") -> str:
        """The domain owning a block. A block wrongly owned twice (abb_owned_twice) resolves
        to the owner inside `near` when there is one, so each view stays self-consistent."""
        owners = self.owners.get(block) or []
        if near:
            for o in owners:
                if self.within(o, near):
                    return o
        return owners[0] if owners else ""

    def block_label(self, bid: str) -> str:
        b = self.blocks.get(bid)
        return f"{bid} {b.name}" if b and b.name else bid


def _segment(dcfg, cap) -> str:
    """One folder name: the domain id, then the capability slug without its own id, so a
    domain's folder carries its identifier (`DOM-CP-061-model-registry`) for link resolvers."""
    did = dcfg.domain_id(cap.id)
    tail = cap.slug or ""
    if tail.startswith(cap.id):
        tail = tail[len(cap.id):]
    tail = tail.strip("-")
    return f"{did}-{tail}" if tail else did


def _folder(dcfg, caps, cap) -> str:
    chain, c = [], cap
    while c:
        chain.append(_segment(dcfg, c))
        c = caps.get(c.parent)
    return os.path.join(dcfg.resolve(dcfg.dir), *reversed(chain))


def _scan_docs(root: str) -> dict:
    """Domain documents anywhere under root, by the id their front matter declares."""
    found = {}
    if not os.path.isdir(root):
        return found
    for d, _dirs, files in os.walk(root):
        for f in files:
            if not f.endswith(".md"):
                continue
            p = os.path.join(d, f)
            try:
                with open(p, encoding="utf-8-sig") as fh:
                    text = fh.read()
            except OSError:
                continue
            if not re.search(r"(?m)^pattern_type:\s*domain\s*$", text[:4000]):
                continue
            meta = doc.front_matter(text)
            dm = meta.get("domain") if isinstance(meta, dict) else None
            if isinstance(dm, dict) and dm.get("id"):
                found.setdefault(str(dm["id"]), p)
    return found


def build(cfg, dcfg) -> Tree:
    caps = cat.capabilities(dcfg)
    cat.realisation(dcfg, caps)
    blocks = cat.blocks(dcfg)
    domains, by_cap = {}, {}
    for cap in caps.values():
        did = dcfg.domain_id(cap.id)
        by_cap[cap.id] = did
        domains[did] = Domain(id=did, capability=cap, folder=_folder(dcfg, caps, cap))
    for d in domains.values():
        d.parent = by_cap.get(d.capability.parent, "")
        d.children = [by_cap[c] for c in d.capability.children]
    order = []

    def walk(did):
        order.append(did)
        for c in domains[did].children:
            walk(c)
    for did, d in domains.items():
        if not d.parent:
            walk(did)

    owners = {}
    for d in domains.values():
        for bid, rel in d.capability.realised_by:
            kind = cat.relation(dcfg.realisation, rel)
            if kind == "owned" and bid not in d.owned_direct:
                d.owned_direct.append(bid)
                owners.setdefault(bid, []).append(d.id)
            elif kind == "consumed" and bid not in d.consumed_direct:
                d.consumed_direct.append(bid)
    if dcfg.include_realising:
        for b in blocks.values():
            for abb in b.realises:
                for o in owners.get(abb, [])[:1]:
                    domains[o].realising.setdefault(b.id, abb)
                    break

    tree = Tree(cfg=cfg, dcfg=dcfg, caps=caps, blocks=blocks, domains=domains, order=order,
                by_capability=by_cap, owners=owners)

    scanned = _scan_docs(dcfg.resolve(dcfg.dir))
    for d in domains.values():
        conventional = os.path.join(d.folder, "index.md")
        d.doc = conventional if os.path.exists(conventional) else scanned.get(d.id, "")
        if d.doc:
            d.authored = doc.read(d.doc, d.id, tree.resolve)
    tree.unknown_docs = [(i, p) for i, p in scanned.items() if i not in domains]

    for did in reversed(order):             # children before parents
        d = domains[did]
        owned = list(d.owned_direct)
        consumed = list(d.consumed_direct)
        conns = [(c, d.id) for c in (d.authored.connections if d.authored else [])]
        for c in d.children:
            ch = domains[c]
            owned += [b for b in ch.owned if b not in owned]
            consumed += [b for b in ch.consumed if b not in consumed]
            conns += ch.connections
        d.owned = owned
        d.consumed = [b for b in consumed if b not in owned]
        d.connections = conns

    for did in reversed(order):
        d = domains[did]
        provided = [(p, "") for p in d.ports]
        for c in d.children:
            for p, _via in domains[c].provided:
                if any(not tree.within(tree.resolve(x) or "~", did) for x in p.consumers):
                    provided.append((p, c))
        d.provided = provided

    authored_ports = [p for d in domains.values() for p in d.ports]
    for d in domains.values():
        req = []
        for p in authored_ports:
            if tree.within(p.domain, d.id) or tree.within(d.id, p.domain):
                continue
            for x in p.consumers:
                xd = tree.resolve(x)
                if xd and tree.within(xd, d.id):
                    req.append((p, xd))
                    break
        d.required = req
    return tree


def consumes(tree: Tree, d: Domain) -> list:
    """Domains this one depends on, outside itself: owners of what it consumes, and the
    providers of the ports it requires."""
    out = []
    for b in d.consumed:
        o = tree.owner_of(b)
        if o and not tree.within(o, d.id) and o not in out:
            out.append(o)
    for p, _x in d.required:
        if p.domain not in out:
            out.append(p.domain)
    return out


def where(tree: Tree, d: Domain, block: str) -> str:
    """Which part of d a block it owns sits in: the child holding it, or d itself."""
    o = tree.owner_of(block, near=d.id)
    if not o and block in tree.blocks:
        for dd in tree.domains.values():
            if block in dd.realising:
                o = dd.id
                break
    if not o:
        return ""
    return tree.child_towards(d.id, o) or (d.id if tree.within(o, d.id) else o)


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")
