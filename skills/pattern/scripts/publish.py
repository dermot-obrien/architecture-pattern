#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Publish every model in a folder: render its views, build its deck and PDF.

A model is a document that declares its diagram in front matter. `model scan` finds
them and validates each; this script does the rest, so one command turns a folder of
related models into one set of images and one deck per document.

    python scripts/publish.py <folder> [--recursive] [--no-pdf] [--thumbnails]
                              [--scenario-images] [--no-animate] [--no-deck]
                              [--render auto|always|never] [--no-regions] [--force] [--dry-run]
                              [--json]

Per model, written beside the document:

    <stem>.svg              the structure layer
    scenarios.html          the animated scenario walkthrough, when the model has
                            scenarios (<stem>-scenarios.html beside a document not
                            named index.md); built before the deck, so a deck:html
                            slide that embeds it is current
    lean-canvas.html        for a use case only: one page of who it is for, the value
                            stream stage, the steps, and the building block each step
                            needs (<stem>-lean-canvas.html when the document is not
                            index.md). Generated from the document. A capability area
                            canvas is not written: this skill has no capability-area
                            document.
    <stem>-s1.svg, ...      one static image per scenario, only with --scenario-images
    <stem>-controls.svg     the controls view, when the diagram has a Controls layer: the
                            structure with its control badges and a system-wide strip,
                            composed by `model controls-view` without draw.io; a deck
                            shows it with <!-- deck:image src="./<stem>-controls.svg" -->
    dist/<name>/deck.html   when the document carries deck tags, and deck.pdf with it;
                            --no-deck stops before this, for a site build that makes
                            its own decks from the views written above

Rendering needs draw.io desktop; nothing else here does. --render auto (the default)
renders a view only when it is missing or older than its diagram and draw.io is
installed, and otherwise requires it to be current: exported by hand, from draw.io
desktop or online, and recorded with `model stamp`. --render never never calls draw.io,
for a build machine without it; --render always re-renders every view.

A composite pattern's diagram has a Participating patterns layer of dashed regions, one
per participating pattern; the structure view includes it by default, and --no-regions
leaves it out.

<name> is the document's file stem, or its folder name for an index.md. A model that
fails validation is not published unless --force, because a deck built from a document
and diagram that disagree shows one of them wrongly.

A composite pattern, whose scenario steps run other patterns (a Uses column), has its
composition printed with its notes, from `model composition`. The composition's errors,
the approval gate among them, fail validation like any other, and are listed in full
when the pattern is skipped.

Exit codes: 0 all published, 1 a model failed or was skipped, 2 usage, 3 missing tool.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.dirname(HERE)
SKILLS = os.path.dirname(SKILL_DIR)
NAME_ENDPOINTS = os.path.join(HERE, "name-endpoints.py")
# The layer model keeps for a composite pattern's participating patterns.
REGIONS_LAYER = "Participating patterns"

# Where agents install skills: VS Code with GitHub Copilot, Cursor, Claude Code, Codex and
# Gemini CLI between them read these, in a project and in the user's home directory.
PROJECT_SKILL_DIRS = (".agents/skills", ".github/skills", ".cursor/skills", ".claude/skills",
                      ".codex/skills")
USER_SKILL_DIRS = (".agents/skills", ".copilot/skills", ".cursor/skills", ".claude/skills",
                   ".gemini/skills", ".codex/skills")


def skill_roots():
    """Every directory a dependency may be installed in, in the order they are tried.

    Beside this skill; each directory on AGENT_SKILLS_PATH; the project and user skills
    directories of every agent, since the dependencies may have been installed by a
    different tool; then Claude Code plugins, newest version first. The model skill's own
    resolver searches the same places.
    """
    roots = [SKILLS]
    roots += [p for p in os.environ.get("AGENT_SKILLS_PATH", "").split(os.pathsep) if p]
    for start in (SKILL_DIR, os.getcwd()):
        d = os.path.abspath(start)
        while True:
            roots += [os.path.join(d, *r.split("/")) for r in PROJECT_SKILL_DIRS]
            if os.path.dirname(d) == d:
                break
            d = os.path.dirname(d)
    home = os.path.expanduser("~")
    roots += [os.path.join(home, *r.split("/")) for r in USER_SKILL_DIRS]
    config = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(home, ".claude")
    cache = os.path.join(config, "plugins", "cache")
    if os.path.isdir(cache):
        for market in sorted(os.listdir(cache)):
            for plugin in sorted(os.listdir(os.path.join(cache, market))):
                pdir = os.path.join(cache, market, plugin)
                if not os.path.isdir(pdir):
                    continue
                versions = sorted(os.listdir(pdir), reverse=True, key=lambda v: tuple(
                    int(x) if x.isdigit() else -1 for x in v.split("-")[0].split(".")))
                roots += [os.path.join(pdir, v, "skills") for v in versions]
    return roots


def find_skill(name, entry):
    """The path to `entry` inside the named skill, first found; else where it is expected."""
    for root in skill_roots():
        p = os.path.join(root, name, *entry.split("/"))
        if os.path.exists(p):
            return p
    return os.path.join(SKILLS, name, *entry.split("/"))


MODEL = find_skill("model", "bin/model.py")
DECK = find_skill("markdown-deck", "bin/markdown-deck.mjs")


def run(cmd, timeout=600):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


def names_deck_theme(doc):
    """Whether the document's front matter sets deck_theme."""
    try:
        with open(doc, encoding="utf-8") as fh:
            text = fh.read()
    except OSError:
        return False
    m = re.match(r"---\r?\n(.*?)\r?\n---", text, re.S)
    return bool(m and re.search(r"(?m)^deck_theme\s*:", m.group(1)))


def nonempty(path):
    return os.path.isfile(path) and os.path.getsize(path) > 0


def deck_theme(folder):
    """The bound deck theme, a built-in name or a path to a .css file, or None when the
    repository binds no deckTheme. None leaves the choice to markdown-deck: the document's
    deck_theme, then [suite.markdown-deck] theme, then its own default.

    A repository that keeps its own theme rather than one in the skill names it by path.
    That path is written relative to the binding file, as every other path in that file
    is, so resolve it here; otherwise it would depend on where publish was run from.
    """
    r = run([sys.executable, MODEL, "doctor", "--skill", "pattern",
             "--near", folder, "--json"])
    try:
        doc = json.loads(r.stdout)
        theme = doc["resolved"].get("deckTheme")
    except (ValueError, KeyError):
        return None
    if not theme:
        return None
    if theme.endswith(".css") and not os.path.isabs(theme):
        bindings = doc.get("bindingFile")
        if bindings:
            theme = os.path.normpath(os.path.join(os.path.dirname(bindings), theme))
    return theme


def deck_name(doc):
    stem = os.path.splitext(os.path.basename(doc))[0]
    return os.path.basename(os.path.dirname(os.path.abspath(doc))) if stem == "index" else stem


def drawio_available():
    return run([sys.executable, MODEL, "drawio"]).returncode == 0


def current(image):
    """True when the image's render record matches its diagram."""
    return run([sys.executable, MODEL, "stamp", "--check", image]).returncode == 0


# The rules model reports for a composite pattern, the approval gate among them.
COMPOSITION_RULES = ("uses_", "participant_", "composition_")


def composition_report(doc):
    """(lines, summary) for the participating patterns a composite pattern runs.

    ([], None) when the document runs none, or the model skill predates composing. The
    composition's own findings are in `model scan`'s findings."""
    r = run([sys.executable, MODEL, "composition", doc, "--json"])
    try:
        summary = json.loads(r.stdout).get("summary") or {}
    except ValueError:
        return [], None
    if not summary.get("participations"):
        return [], None
    text = run([sys.executable, MODEL, "composition", doc]).stdout
    return [ln[2:] if ln.startswith("  ") else ln for ln in text.splitlines() if ln.strip()], summary


def regions_layer(diagram):
    """True when the diagram has the participating patterns' regions layer."""
    r = run([sys.executable, MODEL, "layers", diagram, "--json"])
    try:
        return any(x.get("name") == REGIONS_LAYER for x in json.loads(r.stdout))
    except ValueError:
        return False


def _module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _declares_use_case(doc) -> bool:
    with open(doc, encoding="utf-8") as handle:
        head = handle.read(4000)
    return "kind: use-case" in head or "document_type: use-case" in head


def side_notes(doc, dry_run):
    """Scenario warnings, and the use case lean canvas publish already knows how to emit.

    Warnings do not fail the publish. A use case with the use-case skill installed gets
    lean-canvas.html beside it. A pattern, and a document that is not a use case, gets
    neither page.
    """
    if not os.path.isfile(doc):
        return [], True
    notes, ok = [], True
    scenario = _module("pattern_scenario", os.path.join(HERE, "scenario.py"))
    for line in scenario.check_file(doc):
        notes.append(f"scenario  {line}")
    canvas_path = find_skill("use-case", "scripts/lean_canvas.py")
    if not os.path.isfile(canvas_path):
        if _declares_use_case(doc):
            notes.append("lean canvas skipped: the use-case skill is not installed")
            ok = False
        return notes, ok
    name = _module("use_case_lean_canvas", canvas_path).write(doc, dry_run=dry_run)
    if name:
        notes.append(("would write " if dry_run else "wrote ") + name)
    return notes, ok


def publish(entry, theme, pdf, dry_run, thumbnails=False, scenario_images=False, animate=True,
            deck=True, render="auto", has_drawio=True, regions=True):
    """Render one model's views, animate its scenarios and build its deck. Returns (ok, notes)."""
    extra, extra_ok = side_notes(entry["doc"], dry_run)
    notes, ok = list(extra), extra_ok
    docdir = os.path.dirname(entry["doc"])

    # A bare identifier in an interface's Provider or Consumer reaches the deck as it is.
    # Noted rather than failed: the model is unaffected, only the reader is.
    r = run([sys.executable, NAME_ENDPOINTS, entry["doc"], "--check"])
    if r.returncode == 1:
        notes.append("interface endpoints carry an identifier without a name: "
                     f"python {os.path.relpath(NAME_ENDPOINTS)} {entry['doc']}")

    views = [v for v in entry["views"] if scenario_images or not v.get("scenario")]
    has_scenarios = any(v.get("scenario") or v.get("controls") for v in entry["views"])

    # The participating patterns' regions are rendered with the structure by default.
    with_regions = regions and regions_layer(entry["diagram"])
    for v in views:
        out = os.path.join(docdir, v["file"])
        fresh = os.path.exists(out) and current(out)
        if v.get("composed"):
            # The view is composed by the model skill from the structure view,
            # written first above, so it needs no draw.io. It draws on the document as well
            # as the diagram, which its render record does not cover, so it is always
            # recomposed; the output is deterministic, so an unchanged model rewrites it as
            # it was.
            if dry_run:
                notes.append(f"would compose {v['file']}")
                continue
            mode = "never" if render == "never" or not has_drawio else "auto"
            command = "risks-view" if v.get("risks") else "controls-view"
            r = run([sys.executable, MODEL, command, entry["doc"], "--out", out,
                     "--render", mode])
            if r.returncode != 0 or not nonempty(out):
                ok = False
                notes.append(f"compose failed: {v['file']}: {(r.stderr or r.stdout).strip()[:200]}")
            else:
                notes.append(f"composed {v['file']}")
            continue
        if render == "never" or (render == "auto" and (fresh or not has_drawio)):
            if fresh:
                notes.append(f"current {v['file']}")
            elif v.get("scenario"):
                notes.append(f"skipped {v['file']}: a scenario image needs draw.io desktop")
            else:
                ok = False
                state = "is older than its diagram" if os.path.exists(out) else "is missing"
                why = "rendering is off (--render never)" if render == "never" else                     "draw.io desktop is not installed to render it"
                shown = [v['layers'][-1]] + ([REGIONS_LAYER] if with_regions else [])
                flags = " ".join(f'--layer "{x}"' for x in shown)
                notes.append(f"{v['file']} {state} and {why}. Export the "
                             f"{' and '.join(repr(x) for x in shown)} layer(s) by hand, from draw.io "
                             f"desktop or online, then: model stamp {v['file']} --diagram "
                             f"{os.path.basename(entry['diagram'])} {flags}")
            continue
        if not has_drawio:
            ok = False
            notes.append(f"cannot render {v['file']}: --render always needs draw.io desktop")
            continue
        cmd = [sys.executable, MODEL, "render", entry["diagram"], "--out", out]
        if not regions:
            cmd.append("--no-regions")
        for layer in v["layers"]:
            cmd += ["--layer", layer]
        if dry_run:
            notes.append(f"would render {v['file']}")
            continue
        r = run(cmd)
        if r.returncode != 0 or not nonempty(out):
            ok = False
            notes.append(f"render failed: {v['file']}: {(r.stderr or r.stdout).strip()[:200]}")
        else:
            notes.append(f"rendered {v['file']}")

    if animate and has_scenarios:
        stem = os.path.splitext(os.path.basename(entry["doc"]))[0]
        page = "scenarios.html" if stem == "index" else f"{stem}-scenarios.html"
        if dry_run:
            notes.append(f"would animate {page}")
        else:
            mode = "never" if render == "never" or not has_drawio else "auto"
            r = run([sys.executable, MODEL, "animate", entry["doc"], "--render", mode])
            if r.returncode != 0 or not nonempty(os.path.join(docdir, page)):
                ok = False
                notes.append(f"animate failed: {(r.stderr or r.stdout).strip()[:200]}")
            else:
                notes.append(f"animated {page}")

    if not deck:
        return ok, notes
    if not entry["deckTagged"]:
        notes.append("no deck tags; deck skipped")
        return ok, notes

    out_dir = os.path.join(docdir, "dist", deck_name(entry["doc"]))
    cmd = ["node", DECK, "build", entry["doc"], "--out", out_dir]
    # A document's own deck_theme wins over the repository's deckTheme; with neither,
    # markdown-deck resolves the theme itself.
    if theme and not names_deck_theme(entry["doc"]):
        cmd += ["--theme", theme]
    # Explicit either way, so a repository's pdf default cannot override --no-pdf.
    cmd.append("--pdf" if pdf else "--no-pdf")
    if thumbnails:
        cmd.append("--thumbnails")
    if dry_run:
        notes.append(f"would build {os.path.relpath(out_dir, docdir)}")
        return ok, notes
    r = run(cmd)
    html = os.path.join(out_dir, "deck.html")
    if r.returncode != 0 or not nonempty(html):
        return False, notes + [f"deck failed: {(r.stderr or r.stdout).strip()[:300]}"]
    notes.append(f"built {os.path.relpath(html, docdir)}")
    if pdf:
        p = os.path.join(out_dir, "deck.pdf")
        if nonempty(p):
            notes.append(f"built {os.path.relpath(p, docdir)}")
        else:
            ok = False
            notes.append(f"pdf missing: {(r.stderr or r.stdout).strip()[:300]}")
    return ok, notes


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("folder", help="the folder holding the documents to publish")
    ap.add_argument("--recursive", action="store_true",
                    help="also publish the documents in every folder below it")
    ap.add_argument("--no-pdf", action="store_true", help="build the HTML deck only")
    ap.add_argument("--force", action="store_true", help="publish models that fail validation")
    ap.add_argument("--dry-run", action="store_true", help="say what would be done")
    ap.add_argument("--thumbnails", action="store_true",
                    help="slide index shows thumbnails; the default is titles only")
    ap.add_argument("--scenario-images", action="store_true",
                    help="also render one static image per scenario; the walkthrough replaces them")
    ap.add_argument("--no-animate", action="store_true",
                    help="do not build the animated scenario walkthrough")
    ap.add_argument("--render", default="auto", choices=("auto", "always", "never"),
                    help="auto: render a view only when it is missing or stale and draw.io is "
                         "installed; never: require committed, stamped views; always: re-render all")
    ap.add_argument("--no-regions", action="store_true",
                    help="render the structure without the Participating patterns layer")
    ap.add_argument("--no-deck", action="store_true",
                    help="render the views and the walkthrough only; build no deck")
    ap.add_argument("--json", action="store_true",
                    help="print the results as JSON on stdout instead of the report")
    a = ap.parse_args()

    if not os.path.isdir(a.folder):
        print(f"  ! {a.folder}: not a folder", file=sys.stderr)
        return 2
    for path, what in ((MODEL, "model"), (DECK, "markdown-deck")):
        if not os.path.exists(path):
            print(f"  ! the {what} skill is not installed beside this one, on AGENT_SKILLS_PATH "
                  f"or in any agent skills directory ({path})", file=sys.stderr)
            return 3
    if not shutil.which("node"):
        print("  ! node is not on PATH; markdown-deck needs it", file=sys.stderr)
        return 3

    cmd = [sys.executable, MODEL, "scan", a.folder, "--json", "--fail-on", "never"]
    if a.recursive:
        cmd.append("--recursive")
    r = run(cmd)
    try:
        scanned = json.loads(r.stdout)
    except ValueError:
        print(f"  ! model scan failed: {r.stderr.strip()}", file=sys.stderr)
        return 2

    theme = deck_theme(a.folder)
    has_drawio = drawio_available()
    if not a.json:
        engine = run([sys.executable, MODEL, "drawio"]).stdout.strip() if has_drawio else ""
        how = ("the browser engine" if "browser engine" in engine else "draw.io desktop") if has_drawio \
            else "no renderer (draw.io desktop or the browser engine)"
        print(f"  views render with {how}; render mode {a.render}")
    results = []
    for e in scanned["models"]:
        name = os.path.relpath(e["doc"], a.folder)
        # A composite pattern's composition, printed with its notes; its errors, the
        # approval gate among them, are listed in full, since it is fixed there.
        comp_lines, comp_summary = composition_report(e["doc"])
        comp_notes = [f"composition  {ln}" for ln in comp_lines]
        extra = {"composition": comp_summary} if comp_summary else {}
        if e["result"] == "error" and not a.force:
            comp_errs = [f"{f['where']}: {f['message']}" for f in e["findings"]
                         if f["severity"] == "error" and f["rule"].startswith(COMPOSITION_RULES)]
            errs = [f["message"] for f in e["findings"]
                    if f["severity"] == "error" and not f["rule"].startswith(COMPOSITION_RULES)]
            results.append({"doc": name, "status": "skipped",
                            "notes": ["fails validation; fix it or pass --force"]
                                     + comp_errs + errs[:5] + comp_notes, **extra})
            continue
        ok, notes = publish(e, theme, not a.no_pdf, a.dry_run, a.thumbnails,
                            a.scenario_images, not a.no_animate, not a.no_deck,
                            a.render, has_drawio, not a.no_regions)
        results.append({"doc": name, "status": "ok" if ok else "failed",
                        "notes": comp_notes + notes, **extra})

    if a.json:
        print(json.dumps({"folder": a.folder, "theme": theme or "markdown-deck's own", "results": results,
                          "undeclared": scanned.get("skipped", [])}, indent=2))
    else:
        for res in results:
            print(f"  {res['status']:<8} {res['doc']}")
            for n in res["notes"]:
                print(f"           {n}")
        # Not inlined: reusing the f-string's own quote inside it needs Python 3.12.
        shown = theme or "markdown-deck's own"
        print(f"  {len(results)} model(s), theme '{shown}'"
              + (", dry run" if a.dry_run else ""))
    return 0 if all(r["status"] == "ok" for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
