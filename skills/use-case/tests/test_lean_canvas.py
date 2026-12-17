# SPDX-License-Identifier: Apache-2.0
"""The use case lean canvas is generated from the document, and omits nothing it was not given."""
import importlib.util
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "lean_canvas.py"
spec = importlib.util.spec_from_file_location("use_case_lean_canvas", SCRIPT)
canvas = importlib.util.module_from_spec(spec)
spec.loader.exec_module(canvas)

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "uc-900" / "index.md"

NAMED = """---
kind: use-case
value_stream: VS-004
value_stream_stage: Quote
---
# UC-004 Price a quote

| Field | Value |
|---|---|
| Consumer | A broker |

## Scenarios

### S1 Main success scenario

| Step | Actor | Action | Needs |
|---|---|---|---|
| 1 | 01 Broker | asks for a price | ABB-002 |
"""

BARE = """---
kind: use-case
---
# UC-005 A bare use case

| Field | Value |
|---|---|
| Consumer | An analyst |

## Scenarios

### S1 Main

| Step | Action | Interface |
|---|---|---|
| 1 | asks | IF-01 |
"""


class LeanCanvasTest(unittest.TestCase):
    def test_named_stream_stage_and_block_are_shown(self):
        page = canvas.render(NAMED)
        self.assertIn("A broker", page)
        self.assertIn("VS-004", page)
        self.assertIn("Quote", page)
        self.assertIn("asks for a price", page)
        self.assertIn("ABB-002", page)
        self.assertIn("Who it is for", page)
        self.assertIn("Value stream stage", page)

    def test_an_omitted_stream_is_not_named_and_a_table_without_needs_stays_valid(self):
        reading = canvas.read_canvas(BARE)
        self.assertEqual(reading["value_stream"], "")
        self.assertEqual(reading["value_stream_stage"], "")
        self.assertEqual(reading["who"], "An analyst")
        self.assertEqual(reading["scenarios"][0]["steps"][0]["needs"], "")
        page = canvas.render(BARE)
        self.assertIn("not named", page)
        self.assertNotIn("VS-", page)

    def test_the_worked_example_is_not_given_a_stream_or_a_block(self):
        text = EXAMPLE.read_text(encoding="utf-8")
        self.assertNotIn("value_stream", text)
        reading = canvas.read_canvas(text)
        self.assertEqual(reading["who"], "Solution and enterprise architects")
        self.assertEqual(reading["value_stream"], "")
        self.assertEqual(reading["value_stream_stage"], "")
        actions = [step["action"] for step in reading["scenarios"][0]["steps"]]
        self.assertIn("paste the use case", actions)
        self.assertTrue(all(step["needs"] == "" for step in reading["scenarios"][0]["steps"]))
        page = canvas.render(text)
        self.assertNotIn("VS-", page)
        self.assertNotIn("ABB-", page)

    def test_write_puts_the_page_beside_an_index(self):
        with tempfile.TemporaryDirectory() as tmp:
            doc = Path(tmp) / "index.md"
            doc.write_text(BARE, encoding="utf-8")
            self.assertEqual(canvas.write(str(doc)), "lean-canvas.html")
            self.assertTrue((Path(tmp) / "lean-canvas.html").is_file())
            other = Path(tmp) / "notes.md"
            other.write_text("# Not a use case\n", encoding="utf-8")
            self.assertIsNone(canvas.write(str(other)))


if __name__ == "__main__":
    unittest.main()
