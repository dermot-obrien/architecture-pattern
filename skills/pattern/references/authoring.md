<!-- SPDX-License-Identifier: CC-BY-4.0 -->

# Authoring a pattern

Part of the `pattern` skill; [SKILL.md](../SKILL.md) summarises it.

## Exemplars

[exemplars/](exemplars/README.md) holds two finished patterns, AP-951 Dispatch (an architecture pattern) and RA-951 Components in use (a reference architecture), with their bindings in [exemplars/model.toml](exemplars/model.toml). Compare a new or revised pattern against the one of its type: section order, the Connections table's integration point columns, Building Blocks' kind and group, Risks and Controls and Guardrails with their views, and the walkthrough link.

## Bindings

`model.py doctor --skill pattern --json` prints these. Do not guess a path.

| Binding | Used for |
|---|---|
| `siblings.model` | The model CLI, at `<that>/bin/model.py` |
| `siblings.markdown-deck` | The deck CLI, at `<that>/bin/markdown-deck.mjs` |
| `outputDir` | Where a new pattern folder is created by default. Unset, `patterns/` at the repository root: `register.py outdir` prints the folder in use. A type may bind its own `outputDir` (`[suite.pattern.types.<name>] outputDir`), which `register.py outdir --type <name>` prints and `next --type <name>` also searches |
| `idSeries` | The prefix for a new pattern's id when no `types` are bound: `AP`, the architecture pattern's series |
| `types` | The repository's kinds of pattern, if bound, each with its `label`, its own `idSeries` (such as `AP`, `RA`, and `SA` for a solution architecture), how physical it may be, and optionally its own `template` and `outputDir`. Use the labels as the repository's names for them |
| `register` | The register of minted ids, if bound. `register.py next` gives the next free number, from it and from the folders, and `register.py add` gives the pattern its row |
| `template` | The repository's own template for every pattern, if it declares one. A type's own `template` wins over it. `scripts/template.py which [--type <type>]` prints the one to use |
| `deckTheme` | Passed to markdown-deck |
| `ontologySchema` | The repository's own schema, which the section structure is expected to match, if declared. Guidance only; nothing validates a pattern against it |
| `patternsRoot` | Where a participation step's Uses finds the participating pattern. Unset, `outputDir` is used. `doctor` prints the root in use as `composition.patternsRoot` |
| `approvedStatuses` | Front matter statuses the composition's approval gate counts as approved. Default Final, Approved, Active, Published |

The contract is declared in `inputs.toml` beside SKILL.md. The repository answers it in `[suite.pattern]` of its `.agents/skill-bindings.toml`.

## Render, export and animate

With draw.io desktop installed:

```bash
python <model>/bin/model.py render components.drawio --out components.svg --layer Structure
python <model>/bin/model.py animate index.md
```

Without it, draw.io online does the same job by hand. Open the `.drawio`, show only the Structure layer, export it as SVG to `components.svg` beside the diagram, and record what it shows so it is checked for staleness like a render:

```bash
python <model>/bin/model.py stamp components.svg --diagram components.drawio --layer Structure
python <model>/bin/model.py animate index.md
```

`animate` draws on that committed view and never needs draw.io. `python <model>/bin/model.py drawio` says which renderer is in use: draw.io desktop, or, without it, the model skill's browser engine (draw.io's own viewer in a headless Edge or Chrome, which needs Node and Playwright in the workspace), which `render`, `animate` and `publish.py` then use with no hand export. Commit the diagram, the view and its `.render.json` together.

The structure is the one static image. The scenarios are shown by the animated walkthrough, `scenarios.html`, a self-contained page that opens from disk and steps through each scenario on the structure: the step's number on the acting box, the arrow to its target, the rest dimmed. Link to `./scenarios.html` at the top of `## Scenarios` and give it one deck slide:

```markdown
<!-- deck:html src="./scenarios.html" title="Scenario walkthrough" header="true" -->
```

Each scenario keeps its steps table, because the walkthrough is generated from it, but carries no image and no slide tag of its own. Needs, when the table has that column, is the architecture building block the step needs. The context that owns the step is not stored in the table: it is the `part_of` of that block, and where Needs is empty there is no context to show. A `Follows: UC-NNN/S1` line before the table names the use case scenario the pattern scenario realises. `python <skills>/pattern/scripts/scenario.py check index.md` warns when a step's Needs block is not among the blocks that use case scenario names, and stays silent when Follows is absent or that scenario names no blocks. Re-run `animate` after moving shapes. A static image per scenario, the structure plus exactly one overlay, is still available with `render --layer Structure --layer "S1 <name>"` when a medium cannot run the page.

A pattern's controls and guardrails go in a `## Controls and Guardrails` section straight after Scenarios. Its table has the control's id alone in Control and its statement in Description, catalogued (`C-009`) or local to the pattern (`LC-01`), mixed as the Building Blocks table mixes catalogued and local boxes, with the mapping implicit in which it is, and an Enforcement Point cell naming the boxes and connections it applies to. `model sync` draws them as badges on the diagram's Controls layer, and `publish.py` composes the controls view, `<stem>-controls.svg`, from the structure view without draw.io. The slide tag and the image markup are in [solution-and-packs.md](solution-and-packs.md). A Risks section's `<stem>-risks.svg` is placed the same way, before the risks table.

The model skill's references/controls.md has the table syntax and the rules.

## Publish

```bash
python <skills>/pattern/scripts/publish.py <folder>
```

It runs `model scan`, prints the composition of every composite pattern, and for every document that declares a diagram and passes validation it renders `<stem>.svg` beside the document, composes `<stem>-controls.svg` when the diagram has a Controls layer, builds the animated walkthrough when the model has scenarios or controls, writes `lean-canvas.html` beside a use case, then builds `dist/<name>/deck.html` and `deck.pdf` with the bound `deckTheme`. The lean canvas is one page generated from the use case: who it is for, the value stream stage, the steps, and the building block each step needs. A capability area canvas is not written, because neither this skill nor the use-case skill has a capability-area document. `--scenario-images` also renders one `<stem>-sN.svg` per scenario; `--no-animate` skips the walkthrough. `--render auto` (the default) renders a view only when it is missing or older than its diagram and draw.io desktop is installed, and otherwise requires it to be current; `--render never` never calls draw.io, for a build machine without it, and fails naming each view to export and stamp; `--render always` re-renders every view. `--no-deck` stops after the views and the walkthrough, for a site build that builds its own decks from them: run it with `--recursive` over the pattern folders before the site's deck build, so a deck never embeds a missing or stale view. `<name>` is the file stem, or the folder name for an `index.md`. Reference the views in the document by those names. A model that fails validation, including the composition's approval gate, is skipped unless `--force`, and the errors are listed; `--dry-run` says what would be done, `--no-pdf` stops at HTML, and `--thumbnails` opens each deck's slide index with thumbnails rather than titles. The script works on any declared model, so a folder holding a pattern and two alternative views publishes all three in one run.

The document keeps its detail; the deck shows a selection of it. Untagged sections stay document-only, and `deck:skip` removes detail from a slide without removing it from the document.

## Rules that are easy to get wrong

Scenarios are layers, not pages. Duplicating a page regenerates every draw.io cell id, so the overlay arrows stop referencing the real shapes.

A scenario cannot express branching, loops, concurrency or failure paths, because a communication diagram has no combined fragments. Two to four scenarios, each a straight-line flow of roughly five to ten steps. Anything with real alternatives belongs in a sequence diagram, and say so in one line where the reader expects the overlay.

Every diagram carries a key. Omitting it is the most commonly skipped rule and a primary comprehension failure.

A box with no catalogue entry yet takes a local id, a plain number leading its cell such as `01 Gateway` when the binding sets `local_pattern`. The mapping is implicit, as it is for controls: a catalogued id is its own mapping and a local id is unmapped, so no Catalogue Mapping table is needed. Do not invent a catalogue id to get past validation. When the entry exists, `model rename` promotes it. To bring an existing hand-drawn diagram into a model, write its tables, then `model sync --adopt --dry-run` and read what it would tag.

Identifiers are never hyperlinked in body text. Write the plain identifier and its name together; publishing rewrites them.
