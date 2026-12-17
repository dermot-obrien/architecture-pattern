import importlib.util
from pathlib import Path
from types import SimpleNamespace


def test_composed_views_use_their_matching_generators(tmp_path, monkeypatch):
    script = Path(__file__).resolve().parents[1] / "scripts" / "publish.py"
    spec = importlib.util.spec_from_file_location("pattern_publish", script)
    publisher = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(publisher)

    commands = []

    def run(command):
        commands.append(command)
        if "--out" in command:
            Path(command[command.index("--out") + 1]).write_text("view")
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(publisher, "run", run)
    monkeypatch.setattr(publisher, "regions_layer", lambda diagram: False)
    entry = {
        "doc": str(tmp_path / "index.md"),
        "diagram": str(tmp_path / "components.drawio"),
        "views": [
            {"file": "components-controls.svg", "composed": True, "controls": True},
            {"file": "components-risks.svg", "composed": True, "risks": True},
        ],
    }

    ok, _ = publisher.publish(entry, None, False, False, animate=False, deck=False)

    assert ok
    assert [(command[2], Path(command[command.index("--out") + 1]).name)
            for command in commands if "--out" in command] == [
        ("controls-view", "components-controls.svg"),
        ("risks-view", "components-risks.svg"),
    ]


def test_publish_writes_a_use_case_lean_canvas_and_does_not_invent_a_stream(tmp_path):
    script = Path(__file__).resolve().parents[1] / "scripts" / "publish.py"
    spec = importlib.util.spec_from_file_location("pattern_publish_canvas", script)
    publisher = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(publisher)
    doc = tmp_path / "index.md"
    doc.write_text("""---
kind: use-case
document_type: use-case
---
# UC-001 Take an order

| Field | Value |
|---|---|
| Consumer | A buyer |

## Scenarios

### S1 Main

| Step | Action | Needs |
|---|---|---|
| 1 | asks | |
""", encoding="utf-8")
    notes, ok = publisher.side_notes(str(doc), False)
    assert ok
    assert "wrote lean-canvas.html" in notes
    page = (tmp_path / "lean-canvas.html").read_text(encoding="utf-8")
    assert "A buyer" in page and "asks" in page and "not named" in page
    assert "VS-" not in page
