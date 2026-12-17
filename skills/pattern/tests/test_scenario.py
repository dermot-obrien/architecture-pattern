# SPDX-License-Identifier: Apache-2.0
"""A pattern step's derived context, and the check against the use case it follows."""
from pathlib import Path

import importlib.util

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "scenario.py"
spec = importlib.util.spec_from_file_location("pattern_scenario", SCRIPT)
scenario = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scenario)

PATTERN = """---
kind: pattern
id: AP-001
---
# AP-001 Take an order

## Scenarios

### S1 Take an order

Follows: UC-001/S1

| Step | Actor | Target | Action | Connection | Needs |
|---|---|---|---|---|---|
| 1 | ABB-001 Orders | ABB-002 Ledger | records | IF-01 | ABB-001 |
| 2 | ABB-002 Ledger | ABB-001 Orders | diverges | IF-01 | ABB-009 |
| 3 | ABB-001 Orders | ABB-002 Ledger | confirms | IF-01 | |

### S2 No link

| Step | Actor | Target | Action | Needs |
|---|---|---|---|---|
| 1 | ABB-009 Other | ABB-001 Orders | wanders | ABB-009 |
"""

USE_CASE = """---
kind: use-case
id: UC-001
---
# UC-001 Take an order

## Scenarios

### S1 Main success scenario

| Step | Actor | Action | Needs |
|---|---|---|---|
| 1 | Buyer | asks | ABB-001 |
| 2 | Buyer | waits | |
"""

ROOT = Path(__file__).resolve().parents[3]


def test_context_is_part_of_and_an_empty_needs_has_none():
    reading = scenario.read_document(PATTERN, {"ABB-001": "BC-004"})
    first, stray, empty = reading["scenarios"][0]["steps"]
    assert first["needs"] == "ABB-001"
    assert first["context"] == "BC-004"
    assert stray["needs"] == "ABB-009"
    assert "context" not in stray
    assert "needs" not in empty
    assert "context" not in empty
    assert reading["scenarios"][0]["follows"] == "UC-001/S1"
    assert "follows" not in reading["scenarios"][1]


def test_a_block_that_was_not_given_has_no_context():
    reading = scenario.read_document(PATTERN)
    assert "context" not in reading["scenarios"][0]["steps"][0]


def test_check_warns_only_when_the_followed_scenario_names_blocks():
    assert scenario.warnings(PATTERN, {"UC-001": USE_CASE}) == [
        "AP-001 S1 step 2 needs ABB-009, which UC-001/S1 does not name."
    ]


def test_check_stays_silent_without_follows():
    text = PATTERN.replace("Follows: UC-001/S1\n\n", "")
    assert scenario.warnings(text, {"UC-001": USE_CASE}) == []


def test_check_stays_silent_when_the_use_case_names_no_blocks():
    quiet = USE_CASE.replace("ABB-001", "")
    assert scenario.warnings(PATTERN, {"UC-001": quiet}) == []
    bare = """---
kind: use-case
id: UC-001
---
# UC-001 Take an order

## Scenarios

### S1 Main

| Step | Action |
|---|---|
| 1 | asks |
"""
    assert scenario.warnings(PATTERN, {"UC-001": bare}) == []


def test_a_missing_use_case_scenario_is_reported():
    assert scenario.warnings(PATTERN, {}) == [
        "AP-001 S1 follows UC-001/S1, and that use case scenario was not found.",
    ]


def test_a_follows_that_is_not_a_use_case_scenario_is_reported():
    text = PATTERN.replace("Follows: UC-001/S1", "Follows: the-main-flow")
    found = scenario.warnings(text, {"UC-001": USE_CASE})
    assert found[0] == 'AP-001 S1 follows "the-main-flow", which is not a use case scenario (UC-NNN/S1).'


def test_a_table_without_needs_still_reads():
    text = """---
id: AP-002
---
# AP-002 Plain

## Scenarios

### S1 Plain

| Step | Actor | Action |
|---|---|---|
| 1 | 01 Client | asks |
"""
    reading = scenario.read_document(text, {"ABB-001": "BC-001"})
    step = reading["scenarios"][0]["steps"][0]
    assert step == {"step": "1"}
    assert scenario.warnings(text, {}) == []


def test_shipped_examples_stay_silent():
    roots = [
        ROOT / "skills" / "pattern" / "examples",
        ROOT / "skills" / "pattern" / "references" / "exemplars",
        ROOT / "skills" / "use-case" / "examples",
    ]
    for root in roots:
        for path in root.rglob("*.md"):
            assert scenario.warnings(path.read_text(encoding="utf-8"), scenario.load_use_cases(str(ROOT))) == []
