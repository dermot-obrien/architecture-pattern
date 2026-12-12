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
