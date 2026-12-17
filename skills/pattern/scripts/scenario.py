#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Read a pattern scenario's steps, and check them against the use case they follow.

A step's Needs cell is the architecture building block it needs, ABB-NNN, or empty.
The context that owns the step is that block's part_of. It is not a column. Where
Needs is empty, there is no context to show.

    python scenario.py read <pattern.md> [--blocks <file-or-dir>...]
    python scenario.py check <pattern.md> [--root <dir>]

check warns when a step's Needs block is not among the building blocks named by the
use case scenario in Follows (UC-NNN/S1). It stays silent when Follows is absent, or
when that scenario names no blocks. Warnings go to stdout, one per line. Exit 0 with
or without warnings. Exit 1 when the pattern file cannot be read. Exit 2 on usage.

Standard library only. Python 3.11 or newer.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
SCENARIO_KEY = re.compile(r"^(S\d+)\b[\s:.-]*(.*)$")
FOLLOWS_LINE = re.compile(r"^Follows:\s*(\S+)\s*$", re.I)
FOLLOWS_VALUE = re.compile(r"^(UC-\d+)/(S\d+)$")
ABB = re.compile(r"^(ABB-\d{3})\b")
BLOCK_ID = re.compile(r"^(ABB-\d{3})\b")
USE_CASE_ID = re.compile(r"^(UC-\d+)\b")
DOC_ID = re.compile(r"^((?:AP|RA|SA|SD|CL|UC)-\d+)\b")
SKIP_DIRS = {".git", "node_modules", "dist", ".deps", "__pycache__", ".venv"}


def _scalar(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
        return value[1:-1].strip()
    return value.split(" #", 1)[0].strip()


def front_matter(text: str) -> tuple[dict, str]:
    """(mapping of top-level scalars, body). A missing block is ({}, text)."""
    match = re.match(r"---\r?\n(.*?)\r?\n---\r?\n?", text, re.S)
    if not match:
        return {}, text
    meta = {}
    for line in match.group(1).splitlines():
        found = re.match(r"^([A-Za-z_][\w-]*)\s*:\s*(.*)$", line)
        if found:
            meta[found.group(1)] = _scalar(found.group(2))
    return meta, text[match.end():]


def _strip_comments(text: str) -> str:
    return re.sub(r"<!--[\s\S]*?-->", "", text)


def _cells(line: str) -> list[str]:
    inner = line.strip().strip("|")
    return [cell.strip() for cell in inner.split("|")]


def _tables(lines: list[str]) -> list[tuple[list[str], list[list[str]]]]:
    out, header, rows = [], None, []
    for line in lines + [""]:
        if line.strip().startswith("|"):
            cells = _cells(line)
            if all(re.fullmatch(r":?-{2,}:?", cell) for cell in cells):
                continue
            if header is None:
                header = cells
            else:
                rows.append(cells + [""] * (len(header) - len(cells)))
        elif header is not None:
            out.append((header, rows))
            header, rows = None, []
    return out


def _column(header: list[str], name: str):
    for index, cell in enumerate(header):
        if cell.strip().lower() == name:
            return index
    return None


def _scenarios(body: str) -> list[dict]:
    """Scenario readings under ## Scenarios. Follows and Needs are optional."""
    lines = _strip_comments(body).splitlines()
    headings = []
    for index, line in enumerate(lines):
        found = HEADING.match(line)
        if found:
            headings.append((index, len(found.group(1)), found.group(2).strip()))
    start = next((i for i, level, title in headings if level == 2 and title.lower() == "scenarios"), None)
    if start is None:
        return []
    scenarios = []
    for pos, (index, level, title) in enumerate(headings):
        if index <= start or level != 3:
            continue
        key = SCENARIO_KEY.match(title)
        if not key:
            continue
        end = next((headings[j][0] for j in range(pos + 1, len(headings)) if headings[j][1] <= 3), len(lines))
        chunk = lines[index + 1:end]
        follows = ""
        for line in chunk:
            found = FOLLOWS_LINE.match(line.strip())
            if found:
                follows = found.group(1)
                break
        steps = []
        for header, rows in _tables(chunk):
            step_col = _column(header, "step")
            if step_col is None:
                continue
            needs_col = _column(header, "needs")
            for row in rows:
                number = row[step_col].strip() if step_col < len(row) else ""
                if not number:
                    continue
                step = {"step": number}
                if needs_col is not None and needs_col < len(row):
                    block = ABB.match(row[needs_col].strip())
                    if block:
                        step["needs"] = block.group(1)
                steps.append(step)
            break
        scenario = {"key": key.group(1), "name": key.group(2).strip(), "steps": steps}
        if follows:
            scenario["follows"] = follows
        scenarios.append(scenario)
    return scenarios


def _with_context(scenarios: list[dict], blocks: dict[str, str]) -> list[dict]:
    """Copy scenarios, adding context only where Needs names a block that has part_of."""
    out = []
    for scenario in scenarios:
        steps = []
        for step in scenario["steps"]:
            shown = dict(step)
            needs = shown.get("needs") or ""
            context = blocks.get(needs, "") if needs else ""
            if context:
                shown["context"] = context
            steps.append(shown)
        item = dict(scenario)
        item["steps"] = steps
        out.append(item)
    return out


def read_document(text: str, blocks: dict[str, str] | None = None) -> dict:
    """The pattern's scenarios. context is part_of of the block in Needs, or absent.

    blocks maps an architecture building block id to its part_of. An empty Needs cell
    has no context, even when blocks is provided. A Needs cell whose block is not in
    blocks has no context either: nothing is invented.
    """
    meta, body = front_matter(text)
    return {
        "id": _document_id(meta, body),
        "scenarios": _with_context(_scenarios(body), blocks or {}),
    }


def _document_id(meta: dict, body: str) -> str:
    if DOC_ID.match(meta.get("id", "")):
        return DOC_ID.match(meta["id"]).group(1)
    for line in body.splitlines():
        found = HEADING.match(line)
        if found and found.group(1) == "#" and DOC_ID.match(found.group(2).strip()):
            return DOC_ID.match(found.group(2).strip()).group(1)
    return ""


def _label(reading: dict) -> str:
    return reading["id"] or "this pattern"


def blocks_named(text: str, scenario_key: str) -> set[str] | None:
    """ABB ids named by one use case scenario, or None when that scenario is absent.

    An empty set means the scenario is there and names no blocks. That is the case
    the check stays silent for, including a table with no Needs column.
    """
    for scenario in _scenarios(front_matter(text)[1]):
        if scenario["key"] != scenario_key:
            continue
        return {step["needs"] for step in scenario["steps"] if step.get("needs")}
    return None


def warnings(pattern_text: str, use_cases: dict[str, str]) -> list[str]:
    """Warnings for Needs blocks outside the followed use case scenario.

    Silent when Follows is absent, and silent when the followed scenario names no
    blocks. A Follows value that is not UC-NNN/S1, or that names a scenario which
    cannot be read, is one warning: the link is then not checkable.
    """
    reading = read_document(pattern_text)
    label = _label(reading)
    found = []
    for scenario in reading["scenarios"]:
        follows = scenario.get("follows") or ""
        if not follows:
            continue
        match = FOLLOWS_VALUE.match(follows)
        where = f"{label} {scenario['key']}" if label != "this pattern" else scenario["key"]
        if not match:
            found.append(f'{where} follows "{follows}", which is not a use case scenario (UC-NNN/S1).')
            continue
        use_case_id, scenario_key = match.group(1), match.group(2)
        text = use_cases.get(use_case_id)
        named = blocks_named(text, scenario_key) if text is not None else None
        if named is None:
            found.append(f"{where} follows {follows}, and that use case scenario was not found.")
            continue
        if not named:
            continue
        for step in scenario["steps"]:
            needs = step.get("needs") or ""
            if needs and needs not in named:
                found.append(f"{where} step {step['step']} needs {needs}, which {follows} does not name.")
    return found


def _walk_markdown(root: str):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [name for name in dirnames if name not in SKIP_DIRS]
        for name in filenames:
            if name.endswith(".md"):
                yield os.path.join(dirpath, name)


def _read(path: str) -> str:
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def use_case_id(text: str) -> str:
    meta, body = front_matter(text)
    if USE_CASE_ID.match(meta.get("id", "")):
        return USE_CASE_ID.match(meta["id"]).group(1)
    if meta.get("kind") == "use-case" or meta.get("document_type") == "use-case":
        for line in body.splitlines():
            found = HEADING.match(line)
            if found and found.group(1) == "#" and USE_CASE_ID.match(found.group(2).strip()):
                return USE_CASE_ID.match(found.group(2).strip()).group(1)
    return ""


def load_use_cases(root: str) -> dict[str, str]:
    """UC-NNN to the text of each use case document under root."""
    found = {}
    if not root or not os.path.isdir(root):
        return found
    for path in _walk_markdown(root):
        try:
            text = _read(path)
        except OSError:
            continue
        ident = use_case_id(text)
        if ident and ident not in found:
            found[ident] = text
    return found


def block_part_of(text: str) -> tuple[str, str]:
    """(ABB-NNN, part_of) when the document is an architecture building block with both."""
    meta, body = front_matter(text)
    ident = meta.get("id", "")
    if not BLOCK_ID.match(ident):
        for line in body.splitlines():
            found = HEADING.match(line)
            if found and found.group(1) == "#" and BLOCK_ID.match(found.group(2).strip()):
                ident = BLOCK_ID.match(found.group(2).strip()).group(1)
                break
        else:
            ident = ""
    part = meta.get("part_of", "").strip()
    if BLOCK_ID.match(ident) and part:
        return BLOCK_ID.match(ident).group(1), part
    return "", ""


def load_blocks(paths: list[str]) -> dict[str, str]:
    """ABB-NNN to part_of, from the markdown files and directories named."""
    found = {}
    files = []
    for path in paths:
        if os.path.isdir(path):
            files.extend(_walk_markdown(path))
        elif os.path.isfile(path):
            files.append(path)
    for path in files:
        try:
            ident, part = block_part_of(_read(path))
        except OSError:
            continue
        if ident:
            found[ident] = part
    return found


def workspace_root(start: str) -> str:
    directory = os.path.abspath(start)
    if os.path.isfile(directory):
        directory = os.path.dirname(directory)
    while True:
        if os.path.isdir(os.path.join(directory, ".git")):
            return directory
        parent = os.path.dirname(directory)
        if parent == directory:
            return os.path.dirname(os.path.abspath(start)) if os.path.isfile(start) else os.path.abspath(start)
        directory = parent


def check_file(path: str, root: str | None = None) -> list[str]:
    text = _read(path)
    return warnings(text, load_use_cases(root or workspace_root(path)))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    read = sub.add_parser("read", help="print each scenario step's Needs and derived context as JSON")
    read.add_argument("pattern", help="the pattern document")
    read.add_argument("--blocks", nargs="*", default=[],
                      help="architecture building block documents, or directories of them, whose part_of is the context")
    check = sub.add_parser("check", help="warn when a step's Needs block is outside the followed use case scenario")
    check.add_argument("pattern", help="the pattern document")
    check.add_argument("--root", help="where use case documents are sought; default, the pattern's repository")
    args = parser.parse_args(argv)
    if not os.path.isfile(args.pattern):
        print(f"  ! {args.pattern}: not a file", file=sys.stderr)
        return 1
    if args.command == "read":
        reading = read_document(_read(args.pattern), load_blocks(args.blocks))
        json.dump({"id": reading["id"], "scenarios": reading["scenarios"]}, sys.stdout, indent=2)
        print()
        return 0
    for line in check_file(args.pattern, args.root):
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
