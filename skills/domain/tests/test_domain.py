# SPDX-License-Identifier: Apache-2.0
"""The domain skill against a small workspace of two areas and three capabilities.

    python -m unittest discover -s .skills/domain/tests
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
import textwrap
import unittest
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(os.path.dirname(HERE), "scripts")
sys.path.insert(0, SCRIPTS)

from domainlib import env  # noqa: E402

env.import_model()

import domain as cli  # noqa: E402
from domainlib import checks, document, tree as tr  # noqa: E402

BINDINGS = textwrap.dedent("""\
    bindingsVersion = "1.0"

    [model]
    node_id_attrs = ["abb_id", "sbb_id"]
    edge_id_attr  = "iface_id"
    group_attr    = "pattern"
    kind_attr     = "role"
    local_pattern = '[0-9]{1,3}'

    [[markdown.tables]]
    section    = "Building Blocks"
    entity     = "node"
    id_pattern = 'ABB-[0-9]{3}|SBB-[0-9]{3}'
    columns    = { id = "Building Block", label = "Building Block", kind = "Kind", description = "Role in this domain" }

    [[markdown.tables]]
    section    = "Connections"
    entity     = "edge"
    id_pattern = 'IF-[0-9]{2,3}'
    columns    = { id = "Connection", source = "Provider", target = "Consumer", label = "Purpose" }
    order      = ["id", "target", "source", "label"]

    [suite.domain]
    dir      = "../domains"
    register = "../domains/register.csv"

    [[suite.domain.levels]]
    scope     = "capability-area"
    catalogue = "../caps/areas.csv"
    id        = "ID"
    name      = "Name"
    slug      = "slug"

    [[suite.domain.levels]]
    scope         = "capability"
    catalogue     = "../caps/capabilities.csv"
    id            = "id"
    name          = "name"
    slug          = "slug"
    parent        = "area_dir"
    parentPattern = '^(CA-[0-9]{2})'
    page          = "../caps/{parent_slug}/{slug}/index.md"

    [[suite.domain.buildingBlocks]]
    catalogue   = "../abbs.csv"
    id          = "ABB ID"
    name        = "ABB Name"
    description = "Description"
    area        = "L1"

    [[suite.domain.buildingBlocks]]
    catalogue = "../sbbs.csv"
    id        = "id"
    name      = "name"
    realises  = "primary_abb"
    """)

AREAS = 'ID,Name,slug\nCA-01,Alpha,CA-01-alpha\nCA-02,Beta,CA-02-beta\n'
CAPS = ('id,name,slug,area_dir\nCP-001,One,CP-001-one,CA-01-alpha\nCP-002,Two,CP-002-two,CA-01-alpha\n'
        'CP-003,Three,CP-003-three,CA-02-beta\n')
ABBS = ('ABB ID,ABB Name,Description,L1\nABB-001,Gateway,The front door.,Alpha\n'
        'ABB-002,Router,Routes calls.,Alpha\nABB-003,Store,Keeps things.,Beta\n'
        'ABB-004,Orphan,Nobody owns it.,Beta\n')
SBBS = 'id,name,primary_abb\nSBB-001,Gateway product,ABB-001\n'


def cap_page(rows):
    body = "\n".join(f"| {a} | x | {r} |" for a, r in rows)
    return f"---\ntitle: x\n---\n# x\n\n## 4  ABB Realisation\n\n| ABB | Name | Relationship |\n|---|---|---|\n{body}\n"


class Workspace:
    def __init__(self, cp3=(("ABB-003", "Primary"),)):
        self.root = tempfile.mkdtemp()
        w = self.write
        w(".agents/skill-bindings.toml", BINDINGS)
        w("caps/areas.csv", AREAS)
        w("caps/capabilities.csv", CAPS)
        w("abbs.csv", ABBS)
        w("sbbs.csv", SBBS)
        w("caps/CA-01-alpha/CP-001-one/index.md", cap_page([("ABB-001", "Primary"), ("ABB-003", "Supporting")]))
        w("caps/CA-01-alpha/CP-002-two/index.md", cap_page([("ABB-002", "Primary"), ("ABB-001", "Supporting")]))
        w("caps/CA-02-beta/CP-003-three/index.md", cap_page(list(cp3)))

    def write(self, rel, text):
        p = os.path.join(self.root, *rel.split("/"))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        return p

    def read(self, rel):
        with open(os.path.join(self.root, *rel.split("/")), encoding="utf-8") as fh:
            return fh.read()

    def run(self, *argv):
        old = os.getcwd()
        os.chdir(self.root)
        try:
            return cli.main(list(argv))
        finally:
            os.chdir(old)

    def tree(self):
        old = os.getcwd()
        os.chdir(self.root)
        try:
            cfg, dcfg = env.load(near=self.root)
            return tr.build(cfg, dcfg)
        finally:
            os.chdir(old)

    def close(self):
        shutil.rmtree(self.root, ignore_errors=True)


PORT_ROWS = ("| P1 | Gateway API | ABB-001 Gateway | HTTPS | DOM-CP-002, CP-003 | POST /v1 | open-host-service |\n"
             "| P2 | Admin API | ABB-001 Gateway | HTTPS | DOM-CP-002 | | |\n")
PORT_HEADER = ("| Integration point | Name | Part | Protocol | Consumers | Contract | Relationship |\n"
               "|---|---|---|---|---|---|---|\n")


class TreeTest(unittest.TestCase):
    def setUp(self):
        self.ws = Workspace()
        self.assertEqual(self.ws.run("scaffold", "CP-001", "CA-01"), 0)
        p = "domains/DOM-CA-01-alpha/DOM-CP-001-one/index.md"
        text = self.ws.read(p)
        self.assertIn(PORT_HEADER, text)
        self.ws.write(p, text.replace(PORT_HEADER, PORT_HEADER + PORT_ROWS, 1))

    def tearDown(self):
        self.ws.close()

    def test_tree_mirrors_capabilities(self):
        t = self.ws.tree()
        self.assertEqual(t.domains["DOM-CA-01"].children, ["DOM-CP-001", "DOM-CP-002"])
        self.assertEqual(t.domains["DOM-CP-003"].parent, "DOM-CA-02")
        self.assertTrue(t.domains["DOM-CP-001"].doc)
        self.assertFalse(t.domains["DOM-CP-002"].doc)     # implicit

    def test_rollup_owned_and_consumed(self):
        t = self.ws.tree()
        a = t.domains["DOM-CA-01"]
        self.assertEqual(sorted(a.owned), ["ABB-001", "ABB-002"])
        # CP-002 consumes ABB-001, which CA-01 owns, so only ABB-003 is consumed from outside.
        self.assertEqual(a.consumed, ["ABB-003"])
        self.assertEqual(t.domains["DOM-CP-002"].consumed, ["ABB-001"])
        self.assertEqual(tr.consumes(t, a), ["DOM-CP-003"])

    def test_ports_delegate_and_derive(self):
        t = self.ws.tree()
        provided = {p.id: via for p, via in t.domains["DOM-CA-01"].provided}
        # P1 has a consumer outside CA-01, so the parent exposes it; P2 is used only inside.
        self.assertEqual(provided, {"DOM-CP-001/P1": "DOM-CP-001"})
        req = lambda d: sorted(p.id for p, _x in t.domains[d].required)  # noqa: E731
        self.assertEqual(req("DOM-CP-003"), ["DOM-CP-001/P1"])
        self.assertEqual(req("DOM-CA-02"), ["DOM-CP-001/P1"])
        self.assertEqual(req("DOM-CP-002"), ["DOM-CP-001/P1", "DOM-CP-001/P2"])
        self.assertEqual(req("DOM-CA-01"), [])            # provided within itself

    def test_build_is_idempotent_and_check_finds_stale(self):
        self.assertEqual(self.ws.run("build"), 0)
        text = self.ws.read("domains/DOM-CA-01-alpha/index.md")
        self.assertIn("contains: [DOM-CP-001, DOM-CP-002]", text)
        self.assertIn("consumes: [DOM-CP-003]", text)
        self.assertIn("| ABB-001 Gateway | owned | DOM-CP-001 One |", text)
        self.assertIn("| SBB-001 Gateway product | owned | DOM-CP-001 One | Realises ABB-001 |", text)
        self.assertIn("| ABB-003 Store | consumed | DOM-CA-02 Beta |", text)
        self.assertIn("DOM-CP-001/P1", text)
        self.assertEqual(self.ws.run("build", "--check"), 0)
        # A capability now also owns ABB-004: the area's document is behind.
        self.ws.write("caps/CA-01-alpha/CP-002-two/index.md",
                      cap_page([("ABB-002", "Primary"), ("ABB-004", "Primary")]))
        self.assertEqual(self.ws.run("build", "--check"), 1)
        self.assertEqual(self.ws.run("build"), 0)
        self.assertIn("ABB-004 Orphan", self.ws.read("domains/DOM-CA-01-alpha/index.md"))

    def test_authored_text_survives_build(self):
        p = "domains/DOM-CA-01-alpha/index.md"
        self.ws.write(p, self.ws.read(p).replace("What this domain covers", "Hand-written summary"))
        self.ws.run("build")
        self.ws.run("build")
        self.assertIn("Hand-written summary", self.ws.read(p))

    def test_rules(self):
        t = self.ws.tree()
        rules = {f.rule for f in checks.check(t, checks.RULES)}
        self.assertIn("abb_unowned", rules)                 # ABB-004
        self.assertNotIn("abb_owned_twice", rules)
        self.assertNotIn("port_part_missing", rules)

    def test_owned_twice_and_area_drift(self):
        ws = Workspace(cp3=(("ABB-003", "Primary"), ("ABB-002", "Primary")))
        try:
            f = {x.rule: x for x in checks.check(ws.tree(), checks.RULES)}
            self.assertEqual(f["abb_owned_twice"].severity, "error")
            self.assertIn("ABB-002", f["abb_owned_twice"].message)
            # Each owning area still draws the block inside itself, not in the other area.
            from domainlib import render as rd
            t = ws.tree()
            self.assertEqual(rd.group_of(t, t.domains["DOM-CA-02"], "ABB-002", "owned"), "DOM-CP-003")
            self.assertEqual(rd.group_of(t, t.domains["DOM-CA-01"], "ABB-002", "owned"), "DOM-CP-002")
        finally:
            ws.close()

    def test_port_part_must_be_owned(self):
        p = "domains/DOM-CA-01-alpha/DOM-CP-001-one/index.md"
        self.ws.write(p, self.ws.read(p).replace("| P2 | Admin API | ABB-001 Gateway",
                                                 "| P2 | Admin API | ABB-002 Router"))
        rules = {f.rule for f in checks.check(self.ws.tree(), checks.RULES)}
        self.assertIn("port_part_missing", rules)

    def test_views_are_model_diagrams_with_viewpoints(self):
        self.ws.run("build")
        self.assertEqual(self.ws.run("views", "CA-01"), 0)
        base = os.path.join(self.ws.root, "domains", "DOM-CA-01-alpha")
        root = ET.parse(os.path.join(base, "domain.drawio")).getroot()
        layers = {o.get("label"): o.get("viewpoint") for o in root.iter("object")
                  if o.find("mxCell") is not None and o.find("mxCell").get("parent") == "0"}
        self.assertEqual(layers.get("Structure"), "C4 container")
        self.assertEqual(layers.get("Domains"), "C4 system landscape")
        regions = {o.get("domain") for o in root.iter("object") if (o.get("id") or "").startswith("region-")}
        self.assertTrue({"DOM-CP-001", "DOM-CP-002", "DOM-CA-02"} <= regions)
        # The model skill reads the same boxes back from the diagram as from the document.
        from model import drawio, markdown
        cfg, _d = env.load(near=self.ws.root)
        doc_ids = {n.id for n in markdown.read(os.path.join(base, "index.md"), cfg).nodes}
        dia_ids = {n.id for n in drawio.read(os.path.join(base, "domain.drawio"), cfg).nodes}
        self.assertEqual(doc_ids, dia_ids)
        ctx = ET.parse(os.path.join(base, "context.drawio")).getroot()
        ctx_domains = {o.get("domain_id") for o in ctx.iter("object") if o.get("domain_id")}
        self.assertIn("DOM-CP-003", ctx_domains)            # consumer of P1 outside CA-01

    def test_views_keep_a_hand_arrangement(self):
        self.ws.run("build")
        self.assertEqual(self.ws.run("views", "CA-01"), 0)
        path = os.path.join(self.ws.root, "domains", "DOM-CA-01-alpha", "domain.drawio")
        xml = ET.parse(path)
        box = next(o for o in xml.getroot().iter("object") if o.get("abb_id") == "ABB-001")
        box.find("mxCell/mxGeometry").set("x", "2000")
        xml.write(path, encoding="utf-8")
        self.assertEqual(self.ws.run("views", "CA-01"), 0)
        root = ET.parse(path).getroot()
        boxes = [o for o in root.iter("object") if o.get("abb_id") == "ABB-001"]
        self.assertEqual(len(boxes), 1)
        self.assertEqual(float(boxes[0].find("mxCell/mxGeometry").get("x")), 2000.0)
        region = next(o for o in root.iter("object") if o.get("id") == "region-DOM-CP-001")
        self.assertLessEqual(float(region.find("mxCell/mxGeometry").get("x")), 2000.0 - 20)
        layers = [o.get("label") for o in root.iter("object")
                  if o.find("mxCell") is not None and o.find("mxCell").get("parent") == "0"]
        self.assertEqual(layers.count("Domains"), 1)
        self.assertIn("Structure", layers)
        from model import drawio, markdown
        cfg, _d = env.load(near=self.ws.root)
        doc_ids = {n.id for n in markdown.read(os.path.join(os.path.dirname(path), "index.md"), cfg).nodes}
        self.assertEqual(doc_ids, {n.id for n in drawio.read(path, cfg).nodes})

    def test_register_lists_implicit_domains(self):
        self.assertEqual(self.ws.run("register"), 0)
        reg = self.ws.read("domains/register.csv")
        self.assertIn("DOM-CP-002,Two,capability,CP-002,DOM-CA-01", reg)
        self.assertEqual(self.ws.run("register", "--check"), 0)


class DocumentTest(unittest.TestCase):
    def test_set_keys_replaces_block_lists(self):
        text = "---\ntitle: x\ncontains:\n  - A\n  - B\nother: 1\n---\nbody\n"
        out = document.set_keys(text, {"contains": ["C"], "consumes": []})
        self.assertIn("contains: [C]\nother: 1\nconsumes: []\n---", out)

    def test_replace_block_reports_missing(self):
        out, found = document.replace_block("no markers", "domains", "x")
        self.assertFalse(found)
        self.assertEqual(out, "no markers")


if __name__ == "__main__":
    unittest.main()
