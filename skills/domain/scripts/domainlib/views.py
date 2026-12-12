# SPDX-License-Identifier: Apache-2.0
"""A domain's views, each a C4 view generated from the one model.

    domain.drawio    Structure   C4 container view: the building blocks, in child-domain columns
                     Domains     C4 system landscape: one region per child domain (and per
                                 domain consumed from), round its boxes
                     S1, S2 ...  C4 dynamic views: the scenarios (the model skill's overlays)
                     Controls    the controls badges (the model skill's)
    context.drawio   Context     C4 system context: the domain as one box, its actors, and the
                                 domains it provides ports to and requires ports from

Every layer carries `viewpoint`, naming the C4 view it is, so the semantics are in the
model rather than in a convention. The structure, scenarios and controls are written by the
model skill's own writer, so `model validate` and `model sync` treat domain.drawio as they
treat any pattern's diagram; the regions and the context are added here.
"""
from __future__ import annotations

import os
import subprocess
import sys
import xml.etree.ElementTree as ET

from . import render as rd

VIEWPOINTS = {
    "Structure": "C4 container",
    "Domains": "C4 system landscape",
    "Controls": "controls overlay",
    "Context": "C4 system context",
}
DOMAINS_LAYER_ID = "lyr-domains"

REGION_STYLE = ("rounded=1;arcSize=3;whiteSpace=wrap;html=1;dashed=1;dashPattern=8 6;fillColor=none;"
                "strokeColor=#5B6474;strokeWidth=2;fontColor=#1F2A3D;fontSize=13;fontStyle=1;"
                "verticalAlign=top;align=left;spacingLeft=8;spacingTop=4;pointerEvents=0;")
REGION_CONSUMED = REGION_STYLE.replace("strokeColor=#5B6474", "strokeColor=#9AA3AF").replace(
    "fontColor=#1F2A3D", "fontColor=#6B7280")
DOMAIN_STYLE = ("rounded=1;whiteSpace=wrap;html=1;fillColor=#DAE9F7;strokeColor=#1F2A3D;"
                "strokeWidth=2;fontColor=#1F2A3D;fontSize=15;fontStyle=1;")
NEIGHBOUR_STYLE = ("rounded=1;whiteSpace=wrap;html=1;fillColor=#F1F5F9;strokeColor=#5A5A5A;"
                   "fontColor=#1F2A3D;fontSize=13;")
ACTOR_STYLE = ("shape=umlActor;verticalLabelPosition=bottom;verticalAlign=top;html=1;"
               "outlineConnect=0;fillColor=#FFFFFF;strokeColor=#1F2A3D;fontSize=12;")
PORT_EDGE = ("edgeStyle=orthogonalEdgeStyle;rounded=1;html=1;fontSize=11;strokeColor=#33404F;"
             "fontColor=#33404F;labelBackgroundColor=#FFFFFF;endArrow=block;")


def _esc(s) -> str:
    return (str(s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;").replace("\n", "&#xa;"))


def _tag_layers(root, extra: dict = None) -> None:
    """Wrap each layer cell in an <object> carrying its viewpoint."""
    rt = root.find(".//root")
    for i, el in enumerate(list(rt)):
        if el.tag == "mxCell" and el.get("parent") == "0":
            name = el.get("value") or ""
            vp = (extra or {}).get(el.get("id")) or VIEWPOINTS.get(name)
            if not vp and el.get("id", "").startswith("lyr-") and el.get("id") != DOMAINS_LAYER_ID:
                vp = "C4 dynamic"
            if not vp:
                continue
            obj = ET.Element("object", {"id": el.get("id"), "label": name, "viewpoint": vp})
            cell = ET.SubElement(obj, "mxCell", {k: v for k, v in el.attrib.items()
                                                 if k not in ("id", "value")})
            rt.remove(el)
            rt.insert(i, obj)
            del cell


PER_ROW = 4
HEADER = 60


def _grid(m, d, tree):
    """Positions for drawio.write: actors down the left, the domain's own areas in a grid of
    up to PER_ROW columns, then the areas it consumes from in a band beneath."""
    from model import drawio
    W, H, CG, RG, MG = drawio.NODE_W, drawio.NODE_H, drawio.COL_GAP, drawio.ROW_GAP, drawio.MARGIN
    groups = {}
    for n in m.nodes:
        groups.setdefault(n.group or "", []).append(n)
    order = {g: i for i, g in enumerate(tree.order)}
    actors = groups.pop("Actors", [])
    mine = sorted((g for g in groups if g in tree.domains and tree.within(g, d.id)),
                  key=lambda g: order.get(g, 0))
    rest = sorted((g for g in groups if g not in mine),
                  key=lambda g: (g not in tree.domains, order.get(g, 10 ** 6), g))
    pos = {}
    x0 = MG
    if actors:
        for i, n in enumerate(actors):
            pos[n.id] = (MG, MG + HEADER + i * (H + RG))
        x0 = MG + W + CG
    y = MG
    for band in (mine, rest):
        for start in range(0, len(band), PER_ROW):
            row = band[start:start + PER_ROW]
            tallest = max(len(groups[g]) for g in row)
            for c, g in enumerate(row):
                for i, n in enumerate(groups[g]):
                    pos[n.id] = (x0 + c * (W + CG), y + HEADER + i * (H + RG))
            y += HEADER + tallest * (H + RG) + RG
    return pos


def _untag_layers(root) -> None:
    """Unwrap viewpoint-tagged layers back to plain cells, as the model skill's sync expects."""
    rt = root.find(".//root")
    for i, el in enumerate(list(rt)):
        mx = el.find("mxCell") if el.tag == "object" else None
        if mx is not None and mx.get("parent") == "0":
            cell = ET.Element("mxCell", {"id": el.get("id"), "value": el.get("label") or "",
                                         **{k: v for k, v in mx.attrib.items() if k != "id"}})
            rt.remove(el)
            rt.insert(i, cell)


def _regions(root, cfg, groups: dict, tree, d) -> None:
    """(Re)draw the Domains layer: one region round the boxes of each group, wherever the
    boxes now are, so a hand arrangement keeps its regions."""
    rt = root.find(".//root")
    for el in list(rt):
        mx = el.find("mxCell") if el.tag == "object" else None
        if (el.get("id") or "").startswith("region-") and mx is not None \
                and mx.get("parent") == DOMAINS_LAYER_ID:
            rt.remove(el)
    if not any(el.get("id") == DOMAINS_LAYER_ID for el in rt):
        base = next(i for i, el in enumerate(list(rt)) if el.get("id") == "1")
        rt.insert(base + 1, ET.Element("mxCell", {"id": DOMAINS_LAYER_ID, "value": "Domains",
                                                  "parent": "0"}))
    boxes = {}
    for obj in rt.iter("object"):
        mx = obj.find("mxCell")
        if mx is None or mx.get("vertex") != "1" or mx.get("parent") != "1":
            continue
        nid = next((obj.get(a) for a in cfg.node_attrs if obj.get(a)), "")
        g = groups.get(nid)
        if not g:
            continue
        obj.attrib.pop(cfg.group_attr, None)
        obj.set("domain", g)
        geo = mx.find("mxGeometry")
        boxes.setdefault(g, []).append(tuple(float(geo.get(k) or 0)
                                             for k in ("x", "y", "width", "height")))
    for g, bs in boxes.items():
        x0 = min(b[0] for b in bs) - 20
        y0 = min(b[1] for b in bs) - 52
        x1 = max(b[0] + b[2] for b in bs) + 20
        y1 = max(b[1] + b[3] for b in bs) + 20
        if g in tree.domains:
            dd = tree.domains[g]
            mine = tree.within(g, d.id)
            label = dd.label if mine else f"Consumed from {dd.label}"
            style = REGION_STYLE if mine else REGION_CONSUMED
        else:
            label, style = {"unowned": "Consumed; no owning domain", "Actors": "Actors",
                            "External": "External"}.get(g, g), REGION_CONSUMED
        obj = ET.SubElement(rt, "object", {"id": f"region-{g}", "label": label, "domain": g})
        cell = ET.SubElement(obj, "mxCell", {"style": style, "vertex": "1", "parent": DOMAINS_LAYER_ID})
        ET.SubElement(cell, "mxGeometry", {"x": str(x0), "y": str(y0), "width": str(x1 - x0),
                                           "height": str(y1 - y0), "as": "geometry"})


def structure(tree, d, cfg, out_path: str, relayout: bool = False) -> tuple:
    """(path, how) for domain.drawio. A new diagram is laid out on the grid; an existing one
    is brought into step with the document by the model skill's sync, which keeps where its
    boxes are, unless `relayout`."""
    from model import drawio, markdown, sync as sync_mod
    m = markdown.read(d.doc, cfg)
    rows = rd.block_rows(tree, d)
    owned = {bid: g for bid, _k, g, _r in rows}
    for n in m.nodes:
        k = (n.kind or "").lower()
        n.group = owned.get(n.id) or ("External" if k in ("external", "context") else "Actors")
    groups = {n.id: n.group for n in m.nodes}
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    if os.path.exists(out_path) and not relayout:
        xml = ET.parse(out_path)
        _untag_layers(xml.getroot())
        xml.write(out_path, encoding="utf-8", xml_declaration=False)
        sync_mod.sync(m, out_path, cfg, prune=True)
        how = "synced"
    else:
        original = drawio._layout
        drawio._layout = lambda model: _grid(model, d, tree)
        try:
            drawio.write(m, out_path, cfg, style=getattr(cfg, "style", None) or None)
        finally:
            drawio._layout = original
        how = "laid out"
    xml = ET.parse(out_path)
    root = xml.getroot()
    _regions(root, cfg, groups, tree, d)
    _tag_layers(root)
    ET.indent(xml, space="  ")
    xml.write(out_path, encoding="utf-8", xml_declaration=False)
    return out_path, how


def _port_label(p, d) -> str:
    """A port's own key on its own domain; its full id where it belongs to another, so two
    children's P1s stay apart."""
    return f"{p.key} {p.name}" if p.domain == d.id else f"{p.id} {p.name}"


def context(tree, d, out_path: str) -> str:
    """Write context.drawio: the domain, its actors, its upstream and downstream domains."""
    actors = [(b[0], b[1]) for b in (d.authored.blocks if d.authored else [])
              if b[2] in ("actor", "local", "")]
    up = {}
    for p, _x in d.required:
        up.setdefault(p.domain, []).append(p)
    down = {}
    for p, _via in d.provided:
        for x in p.consumers:
            if x in tree.domains and not tree.within(x, d.id):
                down.setdefault(x, []).append(p)
            elif x not in tree.domains:
                down.setdefault(x, []).append(p)
    W, H, GAP = 220, 70, 40
    cols = max(len(up), len(down), 1)
    width = cols * (W + GAP)
    cx = max(width, W * 2) / 2 - W
    cells = ['<mxCell id="0" />',
             '<object id="1" label="Context" viewpoint="C4 system context"><mxCell parent="0" /></object>']

    def box(cid, label, x, y, w, h, style, attrs=""):
        cells.append(f'<object id="{_esc(cid)}" label="{_esc(label)}"{attrs}>'
                     f'<mxCell style="{style}" vertex="1" parent="1">'
                     f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry" /></mxCell></object>')

    def edge(cid, label, s, t):
        cells.append(f'<object id="{_esc(cid)}" label="{_esc(label)}"><mxCell style="{PORT_EDGE}" '
                     f'edge="1" parent="1" source="{_esc(s)}" target="{_esc(t)}">'
                     f'<mxGeometry relative="1" as="geometry" /></mxCell></object>')

    top, mid, bottom = 40, 260, 480
    me = f"d-{d.id}"
    box(me, f"<b>{d.id}</b><br>{d.name}<br><i>[domain]</i>", cx + W / 2, mid, W * 2, H + 30,
        DOMAIN_STYLE, f' domain_id="{_esc(d.id)}"')
    for i, (did, ports) in enumerate(sorted(up.items())):
        nid = f"up-{did}"
        box(nid, f"<b>{did}</b><br>{tree.domains[did].name}", i * (W + GAP), top, W, H, NEIGHBOUR_STYLE,
            f' domain_id="{_esc(did)}"')
        edge(f"e-{nid}", "; ".join(_port_label(p, d) for p in ports), me, nid)
    for i, (x, ports) in enumerate(sorted(down.items())):
        nid = f"down-{x}"
        lab = f"<b>{x}</b><br>{tree.domains[x].name}" if x in tree.domains else x
        attrs = f' domain_id="{_esc(x)}"' if x in tree.domains else ""
        box(nid, lab, i * (W + GAP), bottom, W, H, NEIGHBOUR_STYLE, attrs)
        edge(f"e-{nid}", "; ".join(_port_label(p, d) for p in ports), nid, me)
    for i, (aid, text) in enumerate(actors):
        nid = f"actor-{aid}"
        box(nid, text, -160, mid - 40 + i * 110, 40, 70, ACTOR_STYLE)
        edge(f"e-{nid}", "uses", nid, me)
    body = "\n        ".join(cells)
    xml = (f'<mxfile host="domain-skill" type="device" compressed="false">\n'
           f'  <diagram id="ctx-{_esc(d.id)}" name="{_esc(d.label)} context">\n'
           f'    <mxGraphModel grid="0" page="1" pageWidth="1920" pageHeight="1080">\n'
           f'      <root>\n        {body}\n      </root>\n    </mxGraphModel>\n  </diagram>\n</mxfile>\n')
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(xml)
    return out_path


def render(model_cli: str, drawio_path: str, svg_path: str, layers=None) -> tuple:
    """(ok, message) from `model render`."""
    cmd = [sys.executable, model_cli, "render", drawio_path, "--out", svg_path, "--format", "svg"]
    for lyr in layers or []:
        cmd += ["--layer", lyr]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    return r.returncode == 0, (r.stdout + r.stderr).strip()
