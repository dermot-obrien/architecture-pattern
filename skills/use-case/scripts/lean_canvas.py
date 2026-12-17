#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""A use case lean canvas: one page generated from the use case document.

Who it is for, the value stream stage, the steps, and the building block each step
needs. Nothing is written that the document does not already say. A document that
omits value_stream or value_stream_stage still has a page; those slots say they are
not named.

    python lean_canvas.py <use-case.md> [--out <file>]

The pattern skill's publish.py writes lean-canvas.html beside a use case (or
<stem>-lean-canvas.html when the document is not index.md). This script does the
same for one file. Exit 0 when a page was written, 1 when the file is not a use
case or cannot be read, 2 on usage.

Standard library only. Python 3.11 or newer.
"""
from __future__ import annotations

import argparse
import html
import os
import re
import sys

HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
SCENARIO_KEY = re.compile(r"^(S\d+)\b[\s:.-]*(.*)$")


def _scalar(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
        return value[1:-1].strip()
    return value.split(" #", 1)[0].strip()


def front_matter(text: str) -> tuple[dict, str]:
    match = re.match(r"---\r?\n(.*?)\r?\n---\r?\n?", text, re.S)
    if not match:
        return {}, text
    meta = {}
    for line in match.group(1).splitlines():
        found = re.match(r"^([A-Za-z_][\w-]*)\s*:\s*(.*)$", line)
        if found:
            meta[found.group(1)] = _scalar(found.group(2))
    return meta, text[match.end():]


def is_use_case(text: str) -> bool:
    meta, _body = front_matter(text)
    return meta.get("kind") == "use-case" or meta.get("document_type") == "use-case"


def _strip_comments(text: str) -> str:
    return re.sub(r"<!--[\s\S]*?-->", "", text)


def _cells(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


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


def _column(header: list[str], *names: str):
    wanted = {name.lower() for name in names}
    for index, cell in enumerate(header):
        if cell.strip().lower() in wanted:
            return index
    return None


def _named(value: str) -> str:
    return value.strip() or "not named"


def read_canvas(text: str) -> dict:
    """The slots of the page, taken from the document. Omitted fields stay empty strings."""
    meta, body = front_matter(text)
    body = _strip_comments(body)
    lines = body.splitlines()
    headings = []
    for index, line in enumerate(lines):
        found = HEADING.match(line)
        if found:
            headings.append((index, len(found.group(1)), found.group(2).strip()))
    title = next((title for _i, level, title in headings if level == 1), meta.get("title", ""))
    who = ""
    for header, rows in _tables(lines):
        field = _column(header, "field")
        value = _column(header, "value")
        if field is None or value is None:
            continue
        for row in rows:
            if row[field].strip().lower() == "consumer" and value < len(row):
                who = row[value].strip()
                break
        if who:
            break
    if not who:
        for header, rows in _tables(lines):
            participant = _column(header, "participant")
            kind = _column(header, "kind")
            if participant is None or kind is None:
                continue
            for row in rows:
                if kind < len(row) and row[kind].strip().lower() == "actor":
                    who = row[participant].strip()
                    break
            if who:
                break
    scenarios = []
    for pos, (index, level, heading) in enumerate(headings):
        if level != 3:
            continue
        key = SCENARIO_KEY.match(heading)
        if not key:
            continue
        end = next((headings[j][0] for j in range(pos + 1, len(headings)) if headings[j][1] <= 3), len(lines))
        steps = []
        for header, rows in _tables(lines[index + 1:end]):
            step_col = _column(header, "step")
            if step_col is None:
                continue
            action_col = _column(header, "action")
            needs_col = _column(header, "needs")
            for row in rows:
                number = row[step_col].strip() if step_col < len(row) else ""
                if not number:
                    continue
                action = row[action_col].strip() if action_col is not None and action_col < len(row) else ""
                needs = row[needs_col].strip() if needs_col is not None and needs_col < len(row) else ""
                steps.append({"step": number, "action": action, "needs": needs})
            break
        scenarios.append({"key": key.group(1), "name": key.group(2).strip(), "steps": steps})
    return {
        "title": title,
        "who": who,
        "value_stream": (meta.get("value_stream") or "").strip(),
        "value_stream_stage": (meta.get("value_stream_stage") or "").strip(),
        "scenarios": scenarios,
    }


def render(text: str) -> str:
    """One self-contained HTML page. Every word is from the document, or 'not named'."""
    canvas = read_canvas(text)
    esc = html.escape
    rows = []
    for scenario in canvas["scenarios"]:
        heading = scenario["key"] + (f" {scenario['name']}" if scenario["name"] else "")
        body = "".join(
            "<tr><td>{}</td><td>{}</td><td>{}</td></tr>".format(
                esc(step["step"]), esc(step["action"]), esc(step["needs"]))
            for step in scenario["steps"])
        if not body:
            body = '<tr><td colspan="3">No steps in this scenario.</td></tr>'
        rows.append(f"<h2>{esc(heading)}</h2><table><thead><tr>"
                    "<th>Step</th><th>Action</th><th>Building block</th>"
                    f"</tr></thead><tbody>{body}</tbody></table>")
    steps = "\n".join(rows) or "<p>No scenarios.</p>"
    title = esc(canvas["title"] or "Use case")
    return f"""<!DOCTYPE html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<title>{title}</title>
<style>
  @page {{ size: A4 landscape; margin: 14mm; }}
  body {{ font: 15px/1.45 "Segoe UI", sans-serif; color: #25303F; margin: 24px; }}
  h1 {{ font-size: 22px; margin: 0 0 12px; }}
  h2 {{ font-size: 16px; margin: 18px 0 6px; }}
  dl {{ display: grid; grid-template-columns: 12em 1fr; gap: 4px 16px; margin: 0 0 8px; }}
  dt {{ font-weight: 600; }}
  dd {{ margin: 0; }}
  table {{ width: 100%; border-collapse: collapse; }}
  th, td {{ text-align: left; border-bottom: 1px solid #d5dbe3; padding: 4px 8px; vertical-align: top; }}
  th {{ font-size: 13px; }}
</style>
</head>
<body>
<h1>{title}</h1>
<dl>
  <dt>Who it is for</dt><dd>{esc(_named(canvas["who"]))}</dd>
  <dt>Value stream</dt><dd>{esc(_named(canvas["value_stream"]))}</dd>
  <dt>Value stream stage</dt><dd>{esc(_named(canvas["value_stream_stage"]))}</dd>
</dl>
{steps}
</body>
</html>
"""


def page_name(doc: str) -> str:
    stem = os.path.splitext(os.path.basename(doc))[0]
    return "lean-canvas.html" if stem == "index" else f"{stem}-lean-canvas.html"


def write(doc: str, dry_run: bool = False) -> str | None:
    """Write the page beside a use case document. None when the file is not a use case."""
    with open(doc, encoding="utf-8") as handle:
        text = handle.read()
    if not is_use_case(text):
        return None
    name = page_name(doc)
    if not dry_run:
        path = os.path.join(os.path.dirname(os.path.abspath(doc)), name)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(render(text))
    return name


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("document", help="the use case document")
    parser.add_argument("--out", help="where to write the page; default, beside the document")
    args = parser.parse_args(argv)
    if not os.path.isfile(args.document):
        print(f"  ! {args.document}: not a file", file=sys.stderr)
        return 1
    with open(args.document, encoding="utf-8") as handle:
        text = handle.read()
    if not is_use_case(text):
        print(f"  ! {args.document}: not a use case", file=sys.stderr)
        return 1
    page = render(text)
    if args.out:
        path = args.out
    else:
        path = os.path.join(os.path.dirname(os.path.abspath(args.document)), page_name(args.document))
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(page)
    print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
