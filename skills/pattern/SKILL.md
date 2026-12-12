---
name: pattern
description: Author an architecture pattern as one Markdown document that is also the model and also the deck, at any scope from one recurring problem to a whole domain, platform, hosting profile or epic. Creates the document from a template, generates the draw.io diagram and scenario overlays from its own tables, validates that the diagram and the document agree, animates the scenarios, and publishes HTML slides and a PDF. Use when asked to create, author, scaffold, review or publish a pattern, a reference architecture, a target-state architecture, or an end-to-end architecture document with a component diagram and scenarios.
license: CC-BY-4.0 AND Apache-2.0. Content under CC BY 4.0, code under Apache-2.0; see LICENSE and NOTICE.
compatibility: Python 3.11+ and Node 18+. Requires the `model` skill (diagram-model repository) and the `markdown-deck` skill (markdown-deck repository), installed wherever the agent reads skills. draw.io desktop is optional; without it, views are exported by hand from draw.io desktop or online and stamped. PDF export needs playwright.
metadata:
  version: "0.16.0"
  homepage: https://github.com/dermot-obrien/architecture-pattern
  x-skill-requires: "pkg:generic/dermot-obrien/diagram-model/model ^0.9.0, pkg:generic/dermot-obrien/markdown-deck/markdown-deck ^0.6.0"
  x-derived-from: "https://github.com/dermot-obrien/ai-assisted-architecture/tree/5a1c13860ad5093125afb3c41a82793e084cc0b7/skills/pattern"
---

# Pattern

One document is the source. The diagram is generated from its tables, the deck is generated from its sections, and both are checked against it.

People learning the skill, rather than agents running it, start from the documentation at https://github.com/dermot-obrien/architecture-pattern/tree/main/docs: a quick start, concepts, every binding and flag, and every error message with its fix.

## For Maintainers: Creating Releases

**When asked to create a release or tag a version:**

1. Read `/workspace/docs/RELEASING.md` for complete instructions
2. Verify all dependency versions exist as tags in their repositories
3. Check version compatibility: pattern v0.11.0 requires model >= v0.9.0
4. Update CHANGELOG.md, commit, then tag with: `pattern--v0.X.Y`
5. Push both the commit AND the tag: `git push origin pattern--v0.X.Y`
6. Verify tag is clonable remotely
7. Update quick-start.md if version pins changed

## Step 0, before anything else

Run the resolver and use only the paths it prints:

```bash
python <skills>/model/bin/model.py doctor --skill pattern --json
```

`<skills>` is the directory this skill is installed in, where `model` usually sits beside it. If there is no `<skills>/model`, the model skill was installed elsewhere: look in the other skills directories agents read (`.agents/skills`, `.github/skills`, `.cursor/skills`, `.claude/skills` in the project, and the same under the home directory, plus `~/.copilot/skills`), and if it is in none of them, stop and tell the user to install it from https://github.com/dermot-obrien/diagram-model. The command prints the sibling skills wherever they are installed, the resolved absolute paths for every binding, and a `result` of `ok`, `warn` or `error`. It exits non-zero on `error`.

`python scripts/check.py`, run from the workspace root, is the post-install check: it confirms `model` and `markdown-deck` are installed, then runs the same `doctor`.

Do not proceed on an error, and do not guess a path. Every path this skill needs comes from that output:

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

The contract is declared in `inputs.toml` beside this file. The repository answers it in `[suite.pattern]` of its `.agents/skill-bindings.toml`.

### Links to each box's page

The model skill's own bindings in the same file, `[model] link_site` and `link_target` and the `[[links]]` rules, make each declared id a link to its page in the walkthrough and in draw.io. They are `model` bindings, not `[suite.pattern]` ones; [references/links.md](references/links.md) shows them.

## Prerequisites

| Skill | Why |
|---|---|
| `model` | Generates and validates the diagram from the document's tables, and resolves the bindings above |
| `markdown-deck` | Turns tagged sections into HTML slides and a PDF |

If `doctor` does not list both under `siblings`, stop and tell the user to install the missing one: `model` from https://github.com/dermot-obrien/diagram-model, `markdown-deck` from https://github.com/dermot-obrien/markdown-deck. Do not improvise a substitute: the diagram's identifier conventions and the document's tag vocabulary are what make the three parts agree, and a hand-rolled version of either diverges silently.

## What a pattern is

Every architecture model is a pattern: building blocks, the interfaces between them and the scenarios that walk across them. What a practice calls its kinds of pattern, such as an architecture pattern (technology-agnostic, ABBs), a reference architecture (technology-specific, mainly SBBs) and a solution design (one for one consumer, with tables a design assessment reads), is the repository's to say, in `types`; this skill authors every kind the same way.

Shipped templates: `architecture-pattern`, `reference-architecture`, `solution-design`, `solution-architecture`, `collaboration`; `convert` brings old diagrams in.

Patterns differ by semantic type, which has up to three parts:

| Part | Values | Set by |
|---|---|---|
| Type | The names bound in `types`, if any | The author, in front matter as `pattern_type`, or implied by the id's series. `model validate` checks the boxes fit it |
| Scope | `problem` for one recurring problem; `domain`, `capability-area`, `platform`, `application` (one agent or AI application) or `epic` for a composed design | The author, in front matter as `pattern_scope` |
| Abstraction | `conceptual`, `logical`, `physical`, `mixed` | Derived by `model validate` from the kinds of box, never declared |

Every pattern opens with its Summary. For a problem scope it states the problem, the forces it balances and the invariant it enforces, and the pattern is usually short; for a wider scope it says what is covered and names the narrower patterns it applies. Any mix of boxes is allowed: local roles, catalogued logical building blocks and products, and external context. Report the derived abstraction. A conceptual pattern explains and scopes; one that a team will build from must be physical.

## Tying a pattern to capabilities

A pattern may name the capabilities it realises in its front matter, so a capability model can count it as evidence of how far each capability has been defined:

```yaml
realises: [CAP-012]          # the capabilities this pattern realises
flows: [take-order]          # optional: only these flows of them; omit to cover every flow
references:
  - { type: cost-model, path: "../cost/order-intake.xlsx" }
  - { type: evidence, path: "../../evaluations/order-intake-trial/" }
```

`realises` is optional; a pattern without it is valid and counts toward no capability. This skill records the fields and does not interpret them; a capability model that reads them decides what they are worth. What it has to go on is the derived abstraction together with the references: a logical pattern, every box an ABB, shows the capability's building blocks have been decided; a physical pattern, every box an SBB, with a `cost-model` reference shows it can be built and costed; an `evidence` reference on that physical pattern shows it has been tried.

## Structure

The section list is not arbitrary; each answers a documented failure mode or a standards requirement. It is the same whether you use the generic `assets/template.md` or a repository's own bound template.

| Section | Why it is there |
|---|---|
| Summary, and Non-Goals | The one opening section: for a problem scope the problem, forces and invariant that make a pattern reusable; for a wider scope what it covers and what done looks like. It is also the pull-out decision packs and reports print for a pattern that composes this one. For a wider scope, the dominant failure mode is adoption for legitimacy rather than fit, and non-goals are the cheapest mitigation |
| Quality Attributes | Six-part scenarios with response measures, so conformance is testable |
| Composition, Building Blocks | The component view, a short paragraph followed by the diagram. arc42 Building Block View, C4 Component level |
| Connections | TOGAF requires interfaces as one of four minimum building-block specification items, and a connection is a consumer using one. Integration points are the primary stability risk |
| Scenarios | Kruchten's "+1" view, whose stated function is validating the design |
| Cross-Cutting Concerns | Identity, security, observability and retry belong to no single component, so a components-and-interfaces structure loses them |
| Variation Points | A path with no escape hatch for legitimate edge cases gets abandoned |
| Decisions, Risks | ISO/IEC/IEEE 42010 requires decisions and rationale. A document claiming no gaps is not believed |

Target at most about ten pages, and far less for a problem-scope pattern. Tables carry the volume; prose is for the architecturally significant minority. Unmaintained detail is the documented decay mode for this artefact.

## Procedure

### 1. Create the document

When `types` are bound, settle the type first, asking the user if the request does not make it plain: a design in ABBs naming no technology is one kind, a design in SBBs and products another. Set `pattern_type` in the front matter, and on a technology-specific pattern `implements: [<its id>]` for the technology-agnostic one it makes concrete; a solution architecture names its reference architectures in `primary_ra` and `realises_ras` instead (Solution architectures, below). Number it first: `python <skills>/pattern/scripts/register.py next --type <type>` (with no `types` bound, plain `next`) prints the next free id in `idSeries`, from the register when one is bound and from the folder names under `patternsRoot` and `outputDir` either way, so a pattern filed into a category folder still counts. Never number a pattern by looking in `outputDir` alone. With no register, `patternsRoot` or `outputDir` bound it scans every folder in the repository and says so on stderr; pass that warning on to the user once. Copy the template `python <skills>/pattern/scripts/template.py which --type <type>` prints (no `--type` without types) into `<ID>-<slug>/index.md` in the folder the user names, else in the folder `register.py outdir` prints: `outputDir`, or the default `patterns/` at the repository root, creating it if need be. When it prints a note that the folder is the default, tell the user once where the pattern went and that `outputDir` changes it. It is the type's own template, else the repository's, else one this skill ships for the type, else `assets/template.md`. Never edit a shipped template; a repository replaces one by binding its own, which `template.py check` holds to the construct the binding reads. Fill it in this order, which is not document order:

Summary (with Non-Goals for a wider scope), then Patterns Applied where published patterns cover part of the design, including every participating pattern a composite pattern's scenarios run (see step 6), then Building Blocks, then Connections. Connections is where most of the thinking happens, and it usually sends you back to revise Building Blocks. A connection is a consumer using an interface its provider offers, so each row names the Consumer before the Provider; `## Interfaces` is the earlier name for the same table and is still read. Write each Consumer and Provider, and each Actor and Target in a scenario's steps, as the identifier followed by the name, as Building Blocks has it (`ABB-901 Retrieval Service`, `04 Identity provider`), never the bare identifier: the table is read on the page and on its deck slide, and a reader should not have to look names up. The model reads only the leading identifier. `python <skills>/pattern/scripts/name-endpoints.py <file-or-folder>` fills in names from the Building Blocks table, and `--check` reports without changing anything; `publish.py` notes any document that still needs it. Only then the diagram, then Scenarios, then the controls and decisions, which are the residue of everything above.

When `register` is bound, give the pattern its row as soon as the folder exists, so no one else takes the number:

```bash
python <skills>/pattern/scripts/register.py add <ID> --name "Order intake" --status Draft --path <outputDir>/AP-007-order-intake --summary "<one line>"
```

It appends the row and refuses an id already there. Appending is deliberate: two branches that each take the next number both change the end of the file, so git reports a conflict where it would otherwise merge a duplicate. After a pattern folder is moved, into a category folder say, `register.py check --fix` corrects its `path`, and its `name` and `status` from the document. `register.py check` alone reports, and fails on a duplicate id.

### 2. Generate the diagram

```bash
python <model>/bin/model.py emit index.md --to drawio --out components.drawio
```

The tables are the model. Every row in Building Blocks becomes a shape carrying its identifier, every row in Connections becomes a labelled connector, and every scenario's steps table becomes a numbered overlay on its own layer.

Generated layout is a mechanical grid, drawn in the house style (the model skill's SKILL.md, under Generating a diagram): boxes coloured by abstraction, ids on catalogued boxes, straight connections arrowed at the provider, a key along the bottom. Give a Connections row a Kind of `secondary` for an identity, account-link or audit flow to draw it dashed. Open the result, arrange it, and save. To bring an older diagram to the house style without moving anything, `python <model>/bin/model.py restyle index.md components.drawio`. From then on use `sync`, never `emit`, because `emit` would discard the arrangement and `sync` preserves it:

```bash
python <model>/bin/model.py sync index.md components.drawio
```

### 3. Check they agree

Declare the diagram in the document's front matter first, so every later step can find it:

```yaml
model:
  diagram: components.drawio
```

```bash
python <model>/bin/model.py validate index.md
```

Report what it finds. The findings that matter are the ones invisible to the eye: an interface wired one way in the table and another on the canvas, an overlay step whose endpoints disagree with its metadata, an identifier drawn twice because a shape was copy-pasted.

### 4. Render or export the view, and animate the scenarios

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

Each scenario keeps its steps table, because the walkthrough is generated from it, but carries no image and no slide tag of its own. Re-run `animate` after moving shapes. A static image per scenario, the structure plus exactly one overlay, is still available with `render --layer Structure --layer "S1 <name>"` when a medium cannot run the page.

A pattern's controls and guardrails go in a `## Controls and Guardrails` section straight after Scenarios. Its table has the control's id alone in Control and its statement in Description, catalogued (`C-009`) or local to the pattern (`LC-01`), mixed as the Building Blocks table mixes catalogued and local boxes, with the mapping implicit in which it is, and an Enforcement Point cell naming the boxes and connections it applies to. `model sync` draws them as badges on the diagram's Controls layer, and `publish.py` composes the controls view, `<stem>-controls.svg`, from the structure view without draw.io. Show the view before the table: give it a slide whose tag sits just before the section's `deck:slide` tag, and an image of it between `deck:skip` tags before the table on the page:

```markdown
<!-- deck:image src="./components-controls.svg" title="Controls and Guardrails: where they apply" header="true" list="Controls and Guardrails" -->

<!-- deck:slide label="Controls and Guardrails" -->

## Controls and Guardrails

<!-- deck:skip -->
![Controls and Guardrails: where they apply](./components-controls.svg)
<!-- /deck:skip -->

| Control | Description | Source Standard/Policy | Enforcement Point |
```

A Risks section's `<stem>-risks.svg` is placed the same way, before the risks table.

The model skill's references/controls.md has the table syntax and the rules.

### 5. Publish the deck

Tag the sections an audience needs, typically six to twelve, then publish the folder:

```bash
python <skills>/pattern/scripts/publish.py <folder>
```

It runs `model scan`, prints the composition of every composite pattern, and for every document that declares a diagram and passes validation it renders `<stem>.svg` beside the document, composes `<stem>-controls.svg` when the diagram has a Controls layer, builds the animated walkthrough when the model has scenarios or controls, then builds `dist/<name>/deck.html` and `deck.pdf` with the bound `deckTheme`. `--scenario-images` also renders one `<stem>-sN.svg` per scenario; `--no-animate` skips the walkthrough. `--render auto` (the default) renders a view only when it is missing or older than its diagram and draw.io desktop is installed, and otherwise requires it to be current; `--render never` never calls draw.io, for a build machine without it, and fails naming each view to export and stamp; `--render always` re-renders every view. `--no-deck` stops after the views and the walkthrough, for a site build that builds its own decks from them: run it with `--recursive` over the pattern folders before the site's deck build, so a deck never embeds a missing or stale view. `<name>` is the file stem, or the folder name for an `index.md`. Reference the views in the document by those names. A model that fails validation, including the composition's approval gate, is skipped unless `--force`, and the errors are listed; `--dry-run` says what would be done, `--no-pdf` stops at HTML, and `--thumbnails` opens each deck's slide index with thumbnails rather than titles. The script works on any declared model, so a folder holding a pattern and two alternative views publishes all three in one run.

The document keeps its detail; the deck shows a selection of it. Untagged sections stay document-only, and `deck:skip` removes detail from a slide without removing it from the document.

### 6. Compose patterns

A composite pattern is one whose scenario steps run other patterns' flows, its participating patterns. Sketch it top down with open participating patterns, `TBD <name>`, and solve each as its own pattern, or compose approved patterns bottom up.

In the scenario's step table, a `Uses` column names on a participation step the participating pattern's id and scenario key, `AP-905 S1`, optionally with a role binding of its boxes to this pattern's, `AP-905 S1 (01=03)`. The step's Actor and Target are where that flow enters and leaves. A scenario another pattern may run declares `Start: <box>` and `Finish: <box>` as separate paragraphs under its heading. List every participating pattern in Patterns Applied, check with `model composition index.md` and `model validate index.md`, and approve the participating patterns before the composite pattern: an approved pattern cannot rest on unapproved or unwritten ones.

Read [references/compose.md](references/compose.md) before composing: it has the notation and its grounding in UML 2.5.1 and BPMN 2.0.2, the join rules, the approval gate, and how the diagram's `Participating patterns` regions, the `[+]` marker and the walkthrough's drill-in work.

A participating pattern is a building block of the composing pattern, at system grain, beside its ABBs and SBBs. Say how it is held in a third column of Patterns Applied, **Aggregation**: `shared` when its building blocks are instances owned and approved elsewhere, such as a governed ingress every agent route uses, or `composite` when this pattern deploys them. Draw in the composing pattern only the boxes its own scenarios touch, and reach the participating pattern only through its Start and Finish boxes and their ports.

### 7. Ports, and replacing a building block

A connection may name the port at each end. Add `Consumer Port` and `Provider Port` columns to Connections, beside the box each belongs to: the interface ids, `I3`, of the ABB or SBB documents. The model skill reads, draws and validates them (its SKILL.md, Ports). Ports are what make a box replaceable: when an SBB is chosen for an ABB the pattern uses, `python <model>/bin/model.py rename index.md ABB-024 SBB-024.1` replaces it in the document and the diagram, every line stays on its port, and `name-endpoints.py` refreshes the names.

Check that every port a pattern uses exists: `python <skills>/pattern/scripts/ports.py` reads each reference architecture's Connections table and the Ports (or Integration Points) table of each ABB and SBB it names, found under `[suite.architecture]` `abbDir` and `sbbDir`. It errs on a blank port where the table has the column, a port the block does not declare, a block with no document, a port used as provided on one line and required on another, and a Connections table with no port columns, and warns on a direction that contradicts the block's own declaration. `--tier 1` limits it to tier 1 documents, `--solutions` adds solution architectures. Fix an undeclared port in the pattern, or, where the block truly offers or needs that interface, add it to the block, numbered after its highest port.

### 8. Summaries and decision packs

Every building block, an ABB, an SBB or a pattern, carries a `## Summary` after its H1: an overview and at most five points of note, no tables (the architecture skill's Building Block Document Standard, section 4). On a pattern it is also the opening section, in place of a Context or Intent. It is a pull-out for generated outputs: a pattern's document never copies its building blocks' Summaries; a decision pack or report pulls them in.

`scripts/pack.mjs` holds what a decision pack needs from the documents, for a repository's own pack builder to call: `packPlan` (the participating patterns a pattern's scenarios run, its building blocks, and those decided already by an approved shared participating pattern), `blockSummary` and `roleOf` (a block's Summary and its role in the pattern), `summariesHtml` (every building block's Summary in one flowing section, each with its role and a link to its document, printed after the pattern in place of the full documents), `patternSummaryHtml` (one page for an approved shared participating pattern), and `usageOf` and `summaryPageHtml` (a block's connections, steps and controls in the pattern, for a report that wants them). It needs `marked` and `gray-matter` from the workspace and does no printing.

### 9. Solution architectures

A solution architecture (SA, `SA-NNN`, three digits so an unpadded id such as NIST's SA-11 never matches) models one solution for one consumer. SA is to RA as SBB is to ABB: the reference architecture says how this kind of thing is built, the solution architecture how this one is. It names the RAs it realises in `primary_ra: RA-NNN` and `realises_ras: [RA-NNN, ...]`, primary first and also listed, as an SBB names `primary_abb` and `realises_abbs`; it does not use `implements`, and never realises an AP. It binds each of the RA's variation points to a choice, and its Conformance table, `| Control | Source | Disposition | Evidence | Decision |`, has exactly one row per effective control it inherits: each realised RA's Controls and Guardrails (`C-NNN`, or a local control keyed by its RA, `RA-NNN:LC-01`) plus, transitively, those of every composite the RA `composes`. Disposition is Inherited, Met, Compensated (an `LC-NN` in Decision, and Evidence) or Exception (an `ADR-NNNN` in Decision). Every SBB box must be accounted for by a realised RA: one of its boxes, an SBB realising one of its ABB boxes, or named in its Variation Points.

Composition: a composite (RA, SA, and a legacy AP) composes any building block (RA, SA, ABB, SBB), except that a legacy AP composes only AP and ABB. ABB and SBB are atomic and compose nothing. An RA may compose an SA, with a warning, since it then serves one consumer.

A paved-road agent needs only a thin SA: front matter, Reference Architectures Realised and Conformance with every row Inherited or Met, about a page. Use the shipped template (`template.py which --type solution-architecture`); file it where `register.py outdir --type solution-architecture` points. Check it with `python <skills>/pattern/scripts/conformance.py <SA>/index.md` (`--all` for every SA in the register, `--json` for findings as JSON); `conformance.py --rules-only <index.md>` checks the composition rules alone on any composite. It prints one summary line and a line per error and warning, and exits 1 on an error.

## Rules that are easy to get wrong

Scenarios are layers, not pages. Duplicating a page regenerates every draw.io cell id, so the overlay arrows stop referencing the real shapes.

A scenario cannot express branching, loops, concurrency or failure paths, because a communication diagram has no combined fragments. Two to four scenarios, each a straight-line flow of roughly five to ten steps. Anything with real alternatives belongs in a sequence diagram, and say so in one line where the reader expects the overlay.

Every diagram carries a key. Omitting it is the most commonly skipped rule and a primary comprehension failure.

A box with no catalogue entry yet takes a local id, a plain number leading its cell such as `01 Gateway` when the binding sets `local_pattern`. The mapping is implicit, as it is for controls: a catalogued id is its own mapping and a local id is unmapped, so no Catalogue Mapping table is needed. Do not invent a catalogue id to get past validation. When the entry exists, `model rename` promotes it. To bring an existing hand-drawn diagram into a model, write its tables, then `model sync --adopt --dry-run` and read what it would tag.

Identifiers are never hyperlinked in body text. Write the plain identifier and its name together; publishing rewrites them.

## Reporting back

Say which of the artefacts you produced (document, diagram, walkthrough, deck), give the counts and the derived abstraction from the validator, the capabilities the pattern `realises` if any, the composition summary and any open participating patterns if it is a composite pattern, name anything that failed and why, and give the paths. Never report a render or a PDF as successful without checking the file exists and is non-empty.
