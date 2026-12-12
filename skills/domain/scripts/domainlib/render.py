# SPDX-License-Identifier: Apache-2.0
"""The generated blocks of a domain document, as Markdown."""
from __future__ import annotations

import os
import re

from . import tree as tr

KIND_ORDER = {"owned": 0, "consumed": 1}


def _rel(src_doc: str, dst: str) -> str:
    r = os.path.relpath(dst, os.path.dirname(src_doc)).replace(os.sep, "/")
    return r if r.startswith(".") else "./" + r


def _cell(s: str) -> str:
    return (s or "").replace("|", "\\|").replace("\n", " ").strip()


def _first_sentence(text: str, limit: int = 140) -> str:
    t = re.split(r"(?<=[.!?])\s", (text or "").strip(), maxsplit=1)[0]
    return t if len(t) <= limit else t[: limit - 1].rstrip() + "…"


def table(header, rows) -> str:
    out = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    out += ["| " + " | ".join(_cell(str(c)) for c in r) + " |" for r in rows]
    return "\n".join(out)


def group_of(tree, d, bid: str, kind: str) -> str:
    """The column a box is drawn in: the child domain holding an owned block, or the
    domain a consumed block comes from (its top-level domain when that is another one)."""
    if kind == "owned":
        return tr.where(tree, d, bid) or d.id
    o = tree.owner_of(bid)
    if not o:
        return "unowned"
    roots = [o] + tree.ancestors(o)
    mine = [d.id] + tree.ancestors(d.id)
    if roots[-1] != mine[-1]:
        return roots[-1]
    return o


def block_rows(tree, d) -> list:
    """(id, kind, group, role) for every block the domain owns, realises or consumes."""
    rows = []
    for bid in d.owned:
        b = tree.blocks.get(bid)
        role = _first_sentence(b.description) if b and b.description else ""
        rows.append((bid, "owned", group_of(tree, d, bid, "owned"), role))
        if tree.dcfg.include_realising:
            for sb in sorted(x.id for x in tree.blocks.values() if bid in x.realises):
                rows.append((sb, "owned", group_of(tree, d, bid, "owned"), f"Realises {bid}"))
    for bid in d.consumed:
        g = group_of(tree, d, bid, "consumed")
        o = tree.owner_of(bid)
        owner = tree.domains[o].label if o in tree.domains else ""
        rows.append((bid, "consumed", g,
                     f"Owned by {owner}" if owner else "Consumed; no domain owns it yet"))
    seen, out = set(), []
    for r in rows:
        if r[0] not in seen:
            seen.add(r[0])
            out.append(r)
    order = {did: i for i, did in enumerate(tree.order)}
    out.sort(key=lambda r: (KIND_ORDER[r[1]], order.get(r[2], 10 ** 6), r[0]))
    return out


def domains_block(tree, d) -> str:
    if not d.children:
        return "_No child domains: this is a leaf domain._"
    rows = []
    for c in d.children:
        ch = tree.domains[c]
        docref = f"[{ch.id}]({_rel(d.doc, ch.doc)})" if ch.doc and d.doc else ch.id
        rows.append((docref, f"{ch.capability.id} {ch.name}", len(ch.owned), len(ch.consumed),
                     "authored" if ch.doc else "implicit"))
    return table(("Domain", "Realises", "Owns", "Consumes", "Document"), rows)


def blocks_block(tree, d) -> str:
    authored = {b[0] for b in (d.authored.blocks if d.authored else [])}
    rows = [(tree.block_label(bid), kind, (tree.domains[g].label if g in tree.domains else g), role)
            for bid, kind, g, role in block_rows(tree, d) if bid not in authored]
    if not rows:
        return "_No building block is owned or consumed through this domain's capabilities yet._"
    return table(("Building Block", "Kind", "Domain", "Role in this domain"), rows)


def rolled_connections(tree, d) -> list:
    """Connections authored in descendants, renumbered for this document."""
    out, n = [], 100
    for c, origin in d.connections:
        if origin == d.id:
            continue
        if tree.cfg.is_local(c.consumer) or tree.cfg.is_local(c.provider):
            continue                            # local ids are scoped to their own document
        n += 1
        out.append((f"IF-{n}", tree.block_label(c.consumer), tree.block_label(c.provider), c.purpose,
                    f"{origin} {c.id}".strip()))
    return out


def connections_block(tree, d) -> str:
    rows = rolled_connections(tree, d)
    if not rows:
        return "_No connections are rolled up from child domains._"
    return table(("Connection", "Consumer", "Provider", "Purpose", "From"), rows)


def _consumers(tree, p) -> str:
    return ", ".join(tree.domains[x].label if x in tree.domains else x for x in p.consumers)


def provided_block(tree, d) -> str:
    rows = [(p.id, p.name, tree.block_label(p.part), p.protocol, _consumers(tree, p), via)
            for p, via in d.provided if via]
    if not rows:
        return "_No integration points are exposed through child domains._"
    return table(("Integration point", "Name", "Part", "Protocol", "Consumers", "Via"), rows)


def required_block(tree, d) -> str:
    rows = [(p.id, p.name, tree.domains[p.domain].label, p.protocol,
             tree.domains[x].label if x in tree.domains else x) for p, x in d.required]
    if not rows:
        return "_This domain needs no integration point of another domain._"
    return table(("Integration point", "Name", "Provider", "Protocol", "Used by"), rows)


VIEWS = (
    ("context", "Context", "C4 system context (level 1): the domain, its actors and the domains "
                           "it exchanges integration points with"),
    ("structure", "Structure", "C4 container view (level 2): the building blocks it owns and consumes, "
                               "in their child domains, and the connections between them"),
)


def views_block(tree, d) -> str:
    if not d.doc:
        return ""
    base = os.path.dirname(d.doc)
    lines = []
    for key, name, what in VIEWS:
        svg = os.path.join(base, f"{key}.svg")
        if os.path.exists(svg):
            lines.append(f"**{name}.** {what}.\n\n![{d.id} {name}](./{key}.svg)\n")
        else:
            lines.append(f"**{name}.** {what}. Not rendered yet: run `domain.py views {d.id} --render`.\n")
    lines.append(table(("View", "C4 view", "Source"), [
        ("Context", "System context (level 1)", f"`{tree.dcfg.context_diagram}`"),
        ("Structure", "Container (level 2)", f"`{tree.dcfg.diagram}`, layer Structure"),
        ("Domains", "System landscape", f"`{tree.dcfg.diagram}`, layer Domains"),
        ("Scenarios", "Dynamic", f"`{tree.dcfg.diagram}`, one layer per scenario"),
        ("Controls", "Overlay", f"`{tree.dcfg.diagram}`, layer Controls"),
        ("Components", "Component (level 3)", "the page of each building block"),
    ]))
    return "\n".join(lines)


def blocks_for(tree, d) -> dict:
    return {
        "domains": domains_block(tree, d),
        "building-blocks": blocks_block(tree, d),
        "connections": connections_block(tree, d),
        "ports-provided": provided_block(tree, d),
        "ports-required": required_block(tree, d),
        "views": views_block(tree, d),
    }


def front_matter_keys(tree, d) -> dict:
    return {
        "contains": list(d.children),
        "consumes": tr.consumes(tree, d),
        "realises_capabilities": [d.capability.id],
    }
