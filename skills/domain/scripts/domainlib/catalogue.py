# SPDX-License-Identifier: Apache-2.0
"""The registers a domain tree is derived from: capabilities, their realisation, blocks.

Nothing here knows a repository's layout; every column and path comes from [suite.domain].
"""
from __future__ import annotations

import csv
import glob
import os
import re
from dataclasses import dataclass, field


@dataclass
class Capability:
    id: str
    name: str
    scope: str
    depth: int
    slug: str = ""
    parent: str = ""
    page: str = ""
    children: list = field(default_factory=list)
    # (block id, relationship text) from the capability's realisation table
    realised_by: list = field(default_factory=list)


@dataclass
class Block:
    id: str
    name: str
    description: str = ""
    area: str = ""
    realises: list = field(default_factory=list)


def read_csv(path: str) -> list:
    with open(path, encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def _parent_of(row: dict, lv) -> str:
    if not lv.parent:
        return ""
    v = (row.get(lv.parent) or "").strip()
    if lv.parent_pattern and v:
        m = re.search(lv.parent_pattern, v)
        v = m.group(1) if m and m.groups() else (m.group(0) if m else "")
    return v


def _page(dcfg, lv, cap, caps) -> str:
    if not lv.page:
        return ""
    parent = caps.get(cap.parent)
    pattern = (lv.page.replace("{id}", cap.id).replace("{slug}", cap.slug or cap.id)
               .replace("{parent}", cap.parent)
               .replace("{parent_slug}", (parent.slug if parent else "") or cap.parent))
    path = dcfg.resolve(pattern)
    if any(ch in path for ch in "*?["):
        hits = sorted(glob.glob(path))
        return hits[0] if hits else ""
    return path if os.path.exists(path) else ""


def capabilities(dcfg) -> dict:
    """Every capability, by id, top level first, with parent and children linked."""
    caps = {}
    for depth, lv in enumerate(dcfg.levels):
        path = dcfg.resolve(lv.catalogue)
        if not os.path.exists(path):
            raise SystemExit(f"  ! [[suite.domain.levels]] {lv.scope}: catalogue not found: {path}")
        for row in read_csv(path):
            cid = (row.get(lv.id) or "").strip()
            if not cid:
                continue
            cap = Capability(id=cid, name=(row.get(lv.name) or "").strip(), scope=lv.scope,
                             depth=depth, slug=(row.get(lv.slug) or "").strip() if lv.slug else "",
                             parent=_parent_of(row, lv))
            caps[cid] = cap
    for depth, lv in enumerate(dcfg.levels):
        for cap in [c for c in caps.values() if c.depth == depth]:
            cap.page = _page(dcfg, lv, cap, caps)
    for cap in caps.values():
        if cap.parent in caps:
            caps[cap.parent].children.append(cap.id)
    return caps


def realisation(dcfg, caps: dict) -> None:
    """Fill each capability's realised_by from the realisation table on its page."""
    from model import markdown
    spec = dcfg.realisation
    want = spec.section.strip().lower()
    for cap in caps.values():
        if not cap.page:
            continue
        with open(cap.page, encoding="utf-8-sig") as fh:
            _meta, body = markdown.front_matter(fh.read())
        for _lv, title, sbody in markdown.sections(markdown._clean(body)):
            # Headings may be numbered: "4  ABB Realisation".
            if re.sub(r"^[0-9.\s]+", "", title).strip().lower() != want:
                continue
            for rows in markdown.tables(sbody):
                for row in rows:
                    bid = markdown._get(row, spec.id_column).strip()
                    m = re.match(r"[A-Za-z]+-[0-9]+(\.[0-9]+)?", bid)
                    if m:
                        cap.realised_by.append((m.group(0), markdown._get(row, spec.relation_column).strip()))


def relation(spec, text: str) -> str:
    """owned, consumed or "" for a realisation table's relationship cell."""
    t = (text or "").strip().lower()
    if any(t.startswith(o.lower()) for o in spec.owned):
        return "owned"
    if any(t.startswith(c.lower()) for c in spec.consumed):
        return "consumed"
    return ""


def blocks(dcfg) -> dict:
    """Every catalogued building block, by id."""
    out = {}
    for bc in dcfg.blocks:
        path = dcfg.resolve(bc.catalogue)
        if not os.path.exists(path):
            raise SystemExit(f"  ! [[suite.domain.buildingBlocks]] catalogue not found: {path}")
        for row in read_csv(path):
            bid = (row.get(bc.id) or "").strip()
            if not bid:
                continue
            realises = re.findall(r"[A-Za-z]+-[0-9]+", row.get(bc.realises, "") or "") if bc.realises else []
            out[bid] = Block(id=bid, name=(row.get(bc.name) or "").strip(),
                             description=(row.get(bc.description) or "").strip() if bc.description else "",
                             area=(row.get(bc.area) or "").strip() if bc.area else "",
                             realises=realises)
    return out
