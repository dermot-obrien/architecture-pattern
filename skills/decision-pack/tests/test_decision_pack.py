# SPDX-FileCopyrightText: 2026 Dermot O'Brien
# SPDX-License-Identifier: Apache-2.0
"""Tests for decision_pack.py that need no browser: bindings, style, links, identifiers,
digests, the snapshot, the bill refresh, build order and verify."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import decision_pack as dp  # noqa: E402

BRIEF = """---
id: DP-ABB-001
title: "Decision pack: ABB-001 Example Block"
version: "1.0"
governance:
  stage: Ready
  endorsements:
    - role: "Primary architect"
      by: "A. Person"
      date: ""
      outcome: "Pending"
pack:
  slug: ABB-001-example
  focal: [ABB-001]
  basis: [docs/basis.md]
---

# Decision pack

See [the block](../index.md) and [the guide](../../../docs/guide.md#start).
"""

BLOCK = """---
id: ABB-001
version: "1.2"
status: Final
governance:
  stage: Ready
---

# ABB-001 Example Block

## Summary

Uses `ABB-002` and `v1.0` with `some_code()`.
"""

BILL = {
    "focal_artefact": "ABB-001",
    "forum": "Review Board",
    "readiness_verdict": "Ready",
    "artefacts": [{"id": "ABB-001", "kind": "abb", "name": "Example Block", "version": "0.1",
                   "status": "Draft", "dir": "blocks/ABB-001", "files": ["index.md"]}],
}


def make_workspace(tmp: Path, bindings: str = "") -> Path:
    (tmp / ".agents").mkdir()
    (tmp / ".agents" / "skill-bindings.toml").write_text(bindings, encoding="utf-8")
    (tmp / "blocks" / "ABB-001" / "pack").mkdir(parents=True)
    (tmp / "blocks" / "ABB-001" / "index.md").write_text(BLOCK, encoding="utf-8")
    (tmp / "blocks" / "ABB-001" / "pack" / "index.md").write_text(BRIEF, encoding="utf-8")
    (tmp / "blocks" / "ABB-001" / "pack" / "bill-of-architecture.json").write_text(json.dumps(BILL), encoding="utf-8")
    (tmp / "docs").mkdir()
    (tmp / "docs" / "basis.md").write_text("basis\n", encoding="utf-8")
    (tmp / "docs" / "guide.md").write_text("---\nslug: /guides/start\n---\n# Guide\n", encoding="utf-8")
    return tmp


def fake_build(pack: dp.Pack) -> None:
    """What build writes, with a one-page PDF in place of the browser's print."""
    import fitz
    boa = dp.refresh_bill(pack, "2026-01-01T00:00:00Z", "2026-01-01T13:00:00+13:00", None)
    zip_sha = dp.build_snapshot_zip(pack, boa)
    doc = fitz.open()
    doc.new_page()
    doc.embfile_add("bill-of-architecture.json", json.dumps(boa).encode(), filename="bill-of-architecture.json")
    doc.save(pack.pdf)
    doc.close()
    pack.sums.write_text(f"{dp.sha256_file(pack.pdf)}  {pack.pdf.name}\n{zip_sha}  {pack.zip.name}\n", encoding="utf-8")


class BindingsTest(unittest.TestCase):
    def test_defaults_and_fallbacks(self):
        with tempfile.TemporaryDirectory() as td:
            root = make_workspace(Path(td), '[suite.markdown-deck]\ntheme = "t.css"\ndocumentBase = "https://x.test/site/"\n'
                                            '[suite.decision-pack]\nclassification = "INTERNAL"\nbogus = 1\n')
            ws = dp.Workspace(root / "blocks")
            self.assertEqual(ws.root, root.resolve())
            self.assertEqual(ws.cfg["theme"], "t.css")
            self.assertEqual(ws.doc_base, "https://x.test/site")
            self.assertEqual(ws.cfg["classification"], "INTERNAL")
            self.assertFalse(ws.cfg["plainIdentifiers"])
            self.assertEqual(ws.unknown, ["bogus"])

    def test_theme_tokens_layer(self):
        with tempfile.TemporaryDirectory() as td:
            root = make_workspace(Path(td), '[suite.decision-pack]\ntheme = "t.css"\nstyles = "p.css"\n')
            (root / ".agents" / "t.css").write_text(":root { --heading: #002f6b; --accent: #abc; }\nbody{color:red}", encoding="utf-8")
            (root / ".agents" / "p.css").write_text(":root { --accent: rgb(10, 20, 30); --pack-muted: #555e70; }", encoding="utf-8")
            tokens = dp.theme_tokens(dp.Workspace(root))
            self.assertEqual(tokens["--heading"], "#002f6b")
            self.assertEqual(tokens["--accent"], "rgb(10, 20, 30)")
            self.assertIn("--rule", tokens)
            self.assertEqual(dp.token_rgb(tokens, "--heading", (0, 0, 0)), (0.0, 47 / 255, 107 / 255))
            self.assertEqual(dp.token_rgb(tokens, "--accent", (0, 0, 0)), (10 / 255, 20 / 255, 30 / 255))
            css = dp.stylesheet(tokens)
            self.assertIn("--pack-band", css)
            self.assertNotIn("color:red", css)

    def test_stylesheet_names_no_colour(self):
        css = dp.BASE_CSS.read_text(encoding="utf-8")
        body = css.split("*/", 2)[-1]
        self.assertNotRegex(body, r"#[0-9a-fA-F]{3,6}\b")


class TextTest(unittest.TestCase):
    def test_links_follow_routes(self):
        with tempfile.TemporaryDirectory() as td:
            root = make_workspace(Path(td), '[suite.decision-pack]\ndocumentBase = "https://x.test/site"\n')
            ws = dp.Workspace(root)
            brief_dir = root / "blocks" / "ABB-001" / "pack"
            out = dp.rewrite_md_links(ws, (brief_dir / "index.md").read_text(encoding="utf-8"), brief_dir)
            self.assertIn("[the block](https://x.test/site/blocks/ABB-001/)", out)
            self.assertIn("[the guide](https://x.test/site/guides/start/#start)", out)

    def test_identifiers_named_once_and_out_of_code(self):
        names = {"ABB-002": "Other Block"}
        line = "Uses `ABB-002` and `ABB-002` with `v1.0` and `some_code()`."
        self.assertEqual(dp.humanise_identifiers(line, names, True),
                         "Uses ABB-002 Other Block and ABB-002 with v1.0 and `some_code()`.")
        self.assertEqual(dp.humanise_identifiers("`ABB-002` Other Block", names, True), "ABB-002 Other Block")
        self.assertEqual(dp.humanise_identifiers(line, {}, False), line)

    def test_paginate_keeps_heading_with_short_table(self):
        html = "<h2>A</h2><p>lead</p><table><tr><td>1</td></tr></table>"
        self.assertIn("<div class=\"keep\"><h2>A</h2><p>lead</p><table>", dp.paginate(html))


class PackTest(unittest.TestCase):
    def test_refresh_bill_follows_documents(self):
        with tempfile.TemporaryDirectory() as td:
            root = make_workspace(Path(td), '[suite.decision-pack]\nclassification = "INTERNAL"\nstandard = "Std 1"\n')
            ws = dp.Workspace(root)
            packs = dp.find_packs(ws)
            self.assertEqual(list(packs), ["DP-ABB-001"])
            pack = packs["DP-ABB-001"]
            self.assertEqual(pack.pdf.name, "ABB-001-example-v1.0-decision-pack.pdf")
            boa = dp.refresh_bill(pack, "2026-01-01T00:00:00Z", "local", None)
            item = boa["artefacts"][0]
            self.assertEqual((item["version"], item["status"], item["governance_stage"]), ("1.2", "Final", "Ready"))
            self.assertEqual(boa["endorsements"][0]["outcome"], "Pending")
            self.assertEqual(boa["classification"], "INTERNAL")
            self.assertEqual([b["path"] for b in boa["basis_files"]], ["docs/basis.md"])
            self.assertEqual(boa["root_digest_sha256"], dp.root_digest(pack.items))

    def test_pinned_blocks_take_their_stage_from_the_companion(self):
        with tempfile.TemporaryDirectory() as td:
            root = make_workspace(Path(td))
            pack = dp.find_packs(dp.Workspace(root))["DP-ABB-001"]
            pack.boa["dependency_version_pins"] = {
                "companion_decision_pack": {"id": "DP-ABB-000"},
                "pinned_blocks": [{"id": "ABB-000", "version": "0.9", "digest": "old", "digest_sha256": "old",
                                   "governance_stage": "Endorsed", "status": "Final"}],
            }
            pin = {"version": "1.0", "root_digest": "r", "root_digest_sha256": "r", "pdf_file": "a.pdf",
                   "pdf_sha256": "p", "snapshot_zip_file": "a.zip", "snapshot_zip_sha256": "z",
                   "items": [{"id": "ABB-000", "version": "1.0", "digest": "d", "digest_sha256": "d" * 64,
                              "governance_stage": "Ready", "status": "Final", "review_state": "sme-validated"}]}
            boa = dp.refresh_bill(pack, "2026-01-01T00:00:00Z", "local", pin)
            pinned = boa["dependency_version_pins"]["pinned_blocks"][0]
            self.assertEqual((pinned["version"], pinned["governance_stage"], pinned["review_state"]),
                             ("1.0", "Ready", "sme-validated"))

    def test_snapshot_is_deterministic_and_verify_catches_changes(self):
        with tempfile.TemporaryDirectory() as td:
            root = make_workspace(Path(td))
            ws = dp.Workspace(root)
            pack = dp.find_packs(ws)["DP-ABB-001"]
            fake_build(pack)
            with zipfile.ZipFile(pack.zip) as zf:
                self.assertIn("blocks/ABB-001/index.md", zf.namelist())
                self.assertTrue(all(i.date_time == dp.ZIP_DATE for i in zf.infolist()))
            first = dp.sha256_file(pack.zip)
            dp.build_snapshot_zip(pack, pack.boa)
            self.assertEqual(first, dp.sha256_file(pack.zip))

            pack = dp.find_packs(ws)["DP-ABB-001"]
            self.assertEqual(dp.verify_pack(pack, record_only=False), [])

            block = root / "blocks" / "ABB-001" / "index.md"
            block.write_text(BLOCK + "\nMore.\n", encoding="utf-8")
            self.assertEqual(dp.verify_pack(pack, record_only=True), [])
            self.assertIn("ABB-001 has changed since the pack was frozen", dp.verify_pack(pack, record_only=False))

            pack.zip.write_bytes(pack.zip.read_bytes() + b"x")
            self.assertTrue(any("does not match" in p for p in dp.verify_pack(pack, record_only=True)))

    def test_build_order_puts_companion_first(self):
        class P:
            def __init__(self, comp):
                self.comp = comp

            def companion_id(self):
                return self.comp

        packs = {"DP-B": P("DP-A"), "DP-A": P(None)}
        self.assertEqual(dp.build_order(packs, ["DP-B", "DP-A"]), ["DP-A", "DP-B"])
        self.assertEqual(dp.build_order(packs, ["DP-B"]), ["DP-B"])
        loop = {"DP-A": P("DP-B"), "DP-B": P("DP-A")}
        with self.assertRaises(SystemExit):
            dp.build_order(loop, ["DP-A", "DP-B"])


if __name__ == "__main__":
    unittest.main()
