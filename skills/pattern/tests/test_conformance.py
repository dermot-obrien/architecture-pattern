"""Tests for scripts/conformance.py: a solution architecture against the RAs it realises."""
import importlib.util
import json
import os
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
_spec = importlib.util.spec_from_file_location("pattern_conformance", SCRIPTS / "conformance.py")
conformance = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(conformance)

BINDINGS = """bindingsVersion = "1.0"

[[catalogues]]
level = "physical"
path  = "../sbbs/sbb-registry.csv"

[suite.pattern]
outputDir    = "../patterns"
patternsRoot = "../patterns"
register     = "../patterns/patterns-registry.csv"
idSeries     = "RA"
approvedStatuses = ["Final"]

[suite.pattern.types.solution-architecture]
idSeries  = "SA"
outputDir = "../solution-architectures"
"""

REGISTER = """id,name,type,path,status
RA-001,Platform,reference-architecture,RA-001-platform,Draft
RA-002,Agent,reference-architecture,RA-002-agent,Draft
AP-001,Legacy,architecture-pattern,AP-001-legacy,Draft
SA-001,Solution,solution-architecture,../solution-architectures/SA-001-solution,Draft
"""

SBBS = """id,name,primary_abb,realises_abbs
SBB-001,Runtime,ABB-001,ABB-001
SBB-002,Store,ABB-002,ABB-002
SBB-003,Search,ABB-003,ABB-003
SBB-009,Stray,ABB-099,ABB-099
"""

PLATFORM_RA = """---
title: "RA-001 Platform"
document_type: pattern
pattern_type: reference-architecture
composed_by: [RA-002]
status: Draft
---

# RA-001 Platform

## Building Blocks

| Building Block | Kind | Role in this reference architecture | Relationship |
|---|---|---|---|
| SBB-001 Runtime | physical | Runs agents | |

## Controls and Guardrails

| Control | Description | Enforcement Point | Applies |
|---|---|---|---|
| C-001 | Platform control | SBB-001 | all |
| LC-01 | Platform local control | SBB-001 | all |
"""

AGENT_RA = """---
title: "RA-002 Agent"
document_type: pattern
pattern_type: reference-architecture
composes: [RA-001]
status: Draft
---

# RA-002 Agent

## Building Blocks

| Building Block | Kind | Role in this reference architecture | Relationship |
|---|---|---|---|
| ABB-002 Store | logical | Holds state | |

## Controls and Guardrails

| Control | Description | Enforcement Point | Applies |
|---|---|---|---|
| C-002 | Agent control | ABB-002 | all |

## Variation Points

- Search: SBB-003 Search, or none.
"""

LEGACY_AP = """---
title: "AP-001 Legacy"
document_type: pattern
pattern_type: architecture-pattern
composes: [ABB-001]
status: Draft
---

# AP-001 Legacy
"""

CONFORMANCE_ROWS = [
    "| C-002 | RA-002 | Met | test plan | |",
    "| C-001 | RA-001 | Inherited | | |",
    "| RA-001:LC-01 | RA-001 | Inherited | | |",
]

BOXES = [
    "| SBB-001 Runtime | physical | Runs the agent | as RA-001 |",
    "| SBB-002 Store | physical | Holds state | realises ABB-002 of RA-002 |",
    "| SBB-003 Search | physical | Searches | variation point Search of RA-002 |",
]


def sa_text(rows=None, boxes=None, primary="RA-002", realises="[RA-002]", composes=""):
    rows = CONFORMANCE_ROWS if rows is None else rows
    boxes = BOXES if boxes is None else boxes
    extra = f"composes: {composes}\n" if composes else ""
    return f"""---
title: "SA-001 Solution"
document_type: pattern
pattern_type: solution-architecture
primary_ra: {primary}
realises_ras: {realises}
{extra}status: Draft
solution_architecture:
  id: SA-001
---

# SA-001 Solution

## Building Blocks

| Building Block | Kind | Role in this pattern | Relationship |
|---|---|---|---|
""" + "\n".join(boxes) + """

## Conformance

| Control | Source | Disposition | Evidence | Decision |
|---|---|---|---|---|
""" + "\n".join(rows) + "\n"


def write(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


@pytest.fixture
def ws(tmp_path, monkeypatch):
    write(tmp_path / ".agents" / "skill-bindings.toml", BINDINGS)
    write(tmp_path / "patterns" / "patterns-registry.csv", REGISTER)
    write(tmp_path / "sbbs" / "sbb-registry.csv", SBBS)
    write(tmp_path / "patterns" / "RA-001-platform" / "index.md", PLATFORM_RA)
    write(tmp_path / "patterns" / "RA-002-agent" / "index.md", AGENT_RA)
    write(tmp_path / "patterns" / "AP-001-legacy" / "index.md", LEGACY_AP)
    write(tmp_path / "solution-architectures" / "SA-001-solution" / "index.md", sa_text())
    monkeypatch.chdir(tmp_path)
    return tmp_path


def run(ws, *args, sa=None):
    if sa is not None:
        write(ws / "solution-architectures" / "SA-001-solution" / "index.md", sa)
    return conformance.main([*args, "--json"])


def findings(capsys):
    return json.loads(capsys.readouterr().out)


def codes(out, level="error"):
    return {f["code"] for f in out["findings"] if f["level"] == level}


def test_compliant_sa_passes(ws, capsys):
    assert run(ws, "--all") == 0
    out = findings(capsys)
    assert out["errors"] == 0 and out["warnings"] == 0
    assert out["checked"]["SA-001"]["controls"] == 3


def test_controls_are_inherited_through_composes(ws, capsys):
    # RA-002 sets only C-002; C-001 and RA-001:LC-01 come from the RA-001 it composes.
    rows = [r for r in CONFORMANCE_ROWS if not r.startswith("| C-001")]
    assert run(ws, "solution-architectures/SA-001-solution/index.md", sa=sa_text(rows=rows)) == 1
    msgs = [f["message"] for f in findings(capsys)["findings"] if f["code"] == "conformance_row"]
    assert any("C-001" in m and "RA-001" in m for m in msgs)


def test_missing_local_control_row_fails(ws, capsys):
    rows = [r for r in CONFORMANCE_ROWS if "LC-01" not in r]
    assert run(ws, "--all", sa=sa_text(rows=rows)) == 1
    assert "conformance_row" in codes(findings(capsys))


def test_exception_without_adr_fails(ws, capsys):
    rows = ["| C-002 | RA-002 | Exception | | none yet |"] + CONFORMANCE_ROWS[1:]
    assert run(ws, "--all", sa=sa_text(rows=rows)) == 1
    assert "exception_adr" in codes(findings(capsys))


def test_exception_with_adr_passes(ws, capsys):
    rows = ["| C-002 | RA-002 | Exception | | ADR-0001 |"] + CONFORMANCE_ROWS[1:]
    assert run(ws, "--all", sa=sa_text(rows=rows)) == 0


def test_unknown_control_row_warns(ws, capsys):
    rows = CONFORMANCE_ROWS + ["| C-099 | RA-002 | Met | review | |"]
    assert run(ws, "--all", sa=sa_text(rows=rows)) == 0
    assert "conformance_unknown" in codes(findings(capsys), "warn")


def test_unlisted_sbb_fails(ws, capsys):
    boxes = BOXES + ["| SBB-009 Stray | physical | Not in any RA | |"]
    assert run(ws, "--all", sa=sa_text(boxes=boxes)) == 1
    out = findings(capsys)
    assert any(f["code"] == "box_unlisted" and "SBB-009" in f["message"] for f in out["findings"])


def test_ap_target_in_realises_ras_fails(ws, capsys):
    assert run(ws, "--all", sa=sa_text(primary="RA-002", realises="[RA-002, AP-001]")) == 1
    assert "realises_ap" in codes(findings(capsys))


def test_primary_not_in_realises_ras_fails(ws, capsys):
    assert run(ws, "--all", sa=sa_text(primary="RA-001", realises="[RA-002]")) == 1
    assert "primary_unlisted" in codes(findings(capsys))


def test_ap_composing_sbb_fails(ws, capsys):
    write(ws / "patterns" / "AP-001-legacy" / "index.md",
          LEGACY_AP.replace("composes: [ABB-001]", "composes: [ABB-001, SBB-001]"))
    assert run(ws, "--rules-only", "patterns/AP-001-legacy/index.md") == 1
    assert "ap_composes" in codes(findings(capsys))


def test_ra_composing_sa_warns(ws, capsys):
    write(ws / "patterns" / "RA-002-agent" / "index.md",
          AGENT_RA.replace("composes: [RA-001]", "composes: [RA-001, SA-001]"))
    assert run(ws, "--rules-only", "patterns/RA-002-agent/index.md") == 0
    assert "ra_composes_sa" in codes(findings(capsys), "warn")


def test_composition_cycle_fails(ws, capsys):
    write(ws / "patterns" / "RA-001-platform" / "index.md",
          PLATFORM_RA.replace("composed_by: [RA-002]", "composes: [RA-002]"))
    assert run(ws, "--rules-only", "patterns/RA-002-agent/index.md") == 1
    assert "composes_cycle" in codes(findings(capsys))


def test_unpadded_nist_id_is_not_a_solution_architecture():
    assert not conformance.COMPOSITE_RE.match("SA-11")
    assert conformance.COMPOSITE_RE.match("SA-011")
