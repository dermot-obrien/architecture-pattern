<!-- SPDX-License-Identifier: CC-BY-4.0 -->

# Changelog

## [0.17.0] - 2026-12-20

### Added

- A scenario step's context is a derived reading, not a column: the `part_of` of the architecture building block in its optional Needs cell. Where Needs is empty, there is no context to show. `scripts/pack.mjs` reads it that way.
- `scripts/scenario.py check` warns when a scenario step's Needs block is not among the building blocks named by the use case scenario in `Follows: UC-NNN/S1`. When Follows is absent, or that scenario names no blocks, the check stays silent.

### Changed

- Requires model 0.14.2 or later, the first whose sync the worked example agrees with.

### Fixed

- The knowledge-retrieval worked example is synced again with the model skill's sync, which since model 0.14.2 writes each scenario's layer in a new order. Its view renders unchanged; only the render record moves.

## [0.16.1] - 2026-12-14

Needs `model` 0.13.0 or later, for palette roles.

### Added

- Two exemplars ship in `references/exemplars/`, AP-951 Dispatch and RA-951 Components in use, each with its diagram, risks and controls views and walkthrough, and the bindings that read them. They describe an invented task dispatcher and are drawn in the skill's neutral palette, `assets/palette.toml`, which a repository replaces with its own through `[palette] file`. `SKILL.md`, `references/authoring.md` and the architecture-pattern and reference-architecture templates point to them, and `docs/exemplars.md` walks through the form section by section.
- The solution design template answers what a design review asks besides what an assessment reads: a Summary; an optional strengths, weaknesses, opportunities and threats table; Placement (hosting, regions, availability zones and resilience tier per building block); Identity and Access (how user access is granted and removed, each service identity and its credential, and where authorisation is managed); Operations rows for security events, audit, dashboards, backup, management access, currency and vendor support; Roles and Support; Actions beside Open Questions; Delivery Horizons; Future Considerations; References; a Glossary; and Document Administration with the design's governance status, its approvals and its version history. A security standards row joins Cross-Cutting Concerns, and the diagram guidance offers an overview layer above the component view. Every existing table and heading is unchanged, so a document written from the template still translates into a design specification as before; the new sections are read by people, not by the specify flow, until the assessment schema has fields for them.
- The template says that a section that does not apply says so and why rather than being deleted, except the model, agent and eval facets and Catalogue Mapping, whose absence is the answer.

### Fixed

- `SKILL.md` and the `template` description of the `types` option in `inputs.toml` name `solution-design` among the shipped templates. It has shipped since 0.13.0, and `builtin:solution-design` binds it, but both lists named only the other three.
- The knowledge-retrieval example contract reads a Connections table or an Interfaces table, and a scenario column named Connection or Interface, so the shipped templates and a document that still says Interfaces share one binding.

## [0.16.0] - 2026-12-12

### Added

- `scripts/ports.py`: an integrity check that every port a reference architecture's Connections table uses is declared in the ABB or SBB it names. Errors for a blank port where the table has the column, an undeclared port, a block with no document, a port used as provided on one line and required on another, and a Connections table without port columns; warnings for a direction that contradicts the block's declaration and an SBB port with no ABB mapping. `--tier N` checks only documents of tier N or better, `--solutions` adds solution architectures (where missing port columns warn, since their template has none), `--json` and `--verbose`. A pattern renumbered from an AP warns rather than errs until its ports are added.
- The solution architecture (SA) type: `assets/templates/solution-architecture.md`, one solution for one consumer. SA is to RA as SBB is to ABB: it names the RAs it realises in `primary_ra` and `realises_ras` (not `implements`), binds the RA's variation points, and has a Conformance table with one row per effective control it inherits. A thin SA for a paved-road agent is about a page.
- `scripts/conformance.py`: checks an SA against its RAs (realised targets exist and are RAs, never an AP; approval gate; one Conformance row per effective control, inherited transitively through `composes`, with Exception needing an ADR and Compensated an LC and evidence; every SBB box accounted for by a realised RA) and the composition rules (composites compose any building block, a legacy AP only AP and ABB, ABB and SBB nothing; cycles; an RA composing an SA warns). `--all`, `--json`, and `--rules-only <index.md>` for any composite.
- `scripts/pack.mjs`: decision pack printing for a pattern.
- A per-type `outputDir` under `[suite.pattern.types.<name>]`: `register.py outdir --type <name>` prints it and `next --type <name>` searches it too.
- `application` as a `pattern_scope`, for one agent or AI application.

### Changed

- `hosting-profile` is no longer listed as a `pattern_scope`.

## [0.15.0] - 2026-10-28

### Added

- A fourth shipped template, `assets/templates/collaboration.md`, for the `collaboration` type, `kind: pattern` with `pattern_type: collaboration` and a `pattern_scope`: participants working together, with the four parts every pattern has (the diagram, Participants, Interactions and Scenarios) and only Purpose besides, as required sections. Its tables are the use case's, so a repository that binds use cases reads it already; one that numbers collaborations binds `[suite.pattern.types.collaboration]` with an `idSeries` such as `CL`, and `template.py which --type collaboration` finds the shipped template. `template.py check` holds it to the binding like the others.
- `SKILL.md` names the shipped types, and points to the new `convert` skill for bringing existing diagrams and notes in as patterns.

## [0.14.0] - 2026-10-28

### Changed

- The shipped templates, and the worked examples, carry `kind: pattern`: the signature the continuum's front matter standard gives a pattern, by which the portfolio skill finds it. With `pattern_type` beside it, a document says what it is in its front matter, and no tool reads its file or folder name to decide.

## [0.13.0] - 2026-10-28

### Added

- A third shipped template, `assets/templates/solution-design.md`, for a `solution-design` type: one solution, for one consumer, that a team builds and runs, instantiating the reference architecture or architecture pattern it names in `implements`. On top of a reference architecture's sections it has tables for who uses the solution, where it sits in the catalogue, stakeholders, constraints, assumptions and obligations, trust zones and data sets, how each building block of the implemented pattern is realised (and any departure), model-backed components, agents, grounding and output handling, evals with separate false positive and false negative ceilings, quality, failure and misuse scenarios with measures, fitness functions, operations, open questions and evidence with its date and design version. Each table's columns are the fields a design assessment reads, so a design specification can be produced from the document row by row. Bind it with `[suite.pattern.types.solution-design]`, `idSeries = "SD"`; `template.py which --type solution-design` finds it with no `template` binding.
- `SKILL.md` describes the solution design, and says that it records no target-state position and no assessment outcome.

## [0.12.0] - 2026-10-17

### Changed

- The default identifier series is `AP`, the architecture pattern's, where it was `PAT`; with the two types bound, `AP` names an architecture pattern and `RA` a reference architecture, so the kind is read from the identifier. The shipped template and the configuration guide say so. The `PAT` and `REF` series are retired; a repository that used them renumbers its documents into `AP` and `RA`.

## [0.11.0] - 2026-10-15

### Added

- `register`, an optional binding: a CSV of every identifier the repository has minted, `id,type,name,status,path,url,summary`, with `path` relative to the register. One file can serve patterns, use cases and your own series, told apart by `type`.
- `scripts/register.py`: `next` prints the next free id from the register and from the folder names under `patternsRoot` and `outputDir`; `add` appends a row and refuses an id already there; `check` fails on a duplicate id or a path that names nothing, and `check --fix` corrects a moved folder's path, keeps `name` and `status` in step with the document, and registers folders with no row. Rows are appended, never inserted, so two branches taking the same number meet as a merge conflict on the register.
- `check.py` runs `register.py check` when a register is bound.
- `types`, an optional binding, `[suite.pattern.types.<name>]` with `label`, `idSeries` and `physical`: the repository's kinds of pattern, such as a technology-agnostic architecture pattern (`AP`, no SBBs) and a technology-specific reference architecture (`RA`, mainly SBBs), each numbered in its own series. `register.py next --type <name>` numbers in a type's series and is required once types are bound; `add` records the type from the id's series; `check` covers every type's series. `model validate` (0.9.0) checks a document's boxes against its type.
- Templates per type: `assets/templates/architecture-pattern.md` (ABBs only) and `assets/templates/reference-architecture.md` (SBBs, with a Realises column and `implements`). A type may bind its own `template`, or `builtin:<name>`; the order is the type's own, then `[suite.pattern] template`, then the shipped one for the type, then `assets/template.md`. `scripts/template.py which --type <type>` prints the one in use.
- `template.py check`, run by `check.py`: every template in use is checked with `model contract` (0.9.0) for the sections, tables and columns the binding reads, so a repository can replace any template so long as it keeps that construct. `check.py` now fails when the template in use does not fit the binding, which includes a repository that binds no `[[markdown.tables]]`.
- Front matter `pattern_type`, and `implements: [AP-004]` for a pattern that makes another concrete; both in the template, commented out or empty.
- Documentation of patterns in category folders under `patternsRoot`, with `outputDir` as the folder new patterns land in.

### Changed

- `outputDir` is optional. Unset, new patterns go in `patterns/` at the repository root; `register.py outdir` prints the folder in use with a note when it is the default, which the agent passes on once, and `check.py` prints the same note. With no `register`, `patternsRoot` or `outputDir` bound, `register.py next` scans every folder in the repository for the highest number and warns that it did, and `check.py` warns about the configuration.
- `SKILL.md` and the template no longer say a reference architecture is a wide-scope pattern: what a practice calls its kinds of pattern is the repository's to bind in `types`. With types bound, the agent settles the type before numbering.
- `SKILL.md` numbers a new pattern with `register.py next`, from the whole tree rather than `outputDir` alone, so a pattern filed into a category folder still counts, and names the new folder `<ID>-<slug>`.
- Requires model ^0.9.0, whose composition reads the register.

## [0.10.3] - 2026-09-30

### Fixed

- publish.py runs on Python 3.11 again. Its summary line reused the f-string's own quote inside a replacement field, which only Python 3.12 accepts, so on 3.11 the post-install check stopped with `SyntaxError: unterminated string literal` before checking anything.

## [0.10.2] - 2026-09-30

### Fixed

- publish.py passes `--theme` only when `deckTheme` is bound and the document sets no `deck_theme`. It used to pass `deckTheme`, or `default` when unset, on every build, which overrode a document's `deck_theme` and `[suite.markdown-deck] theme`. `deckTheme` no longer has a default in inputs.toml.
- The knowledge-retrieval example declares its diagram, so publish.py publishes it, and it uses the animated walkthrough instead of one image per scenario. CI publishes the examples from above their binding files.

### Changed

- Requires model ^0.8.2, whose scan reads each document's own binding file.

## [0.10.1] - 2026-09-30

### Added

- Documentation for people, in the repository's `docs/`: a quick start from an empty folder to a published pattern and a composite pattern, run end to end on Windows in PowerShell and bash; concepts; everyday workflow; composing patterns; a configuration reference covering every `[suite.pattern]` key, the `model` keys a pattern relies on, front matter and environment variables, with a complete binding for the shipped template; a command reference; troubleshooting keyed to the tools' messages and rule ids; and the examples. `SKILL.md` and the skill's README link to it.
- `SKILL.md`'s binding table lists `idSeries`, which the agent uses to number a new pattern.
- `publish.py --help` describes `folder`, `--recursive` and `--json`, and its usage line lists `--json`; `name-endpoints.py --help` describes its paths.

### Fixed

- The template said "What is often called a pattern is a wide-scope pattern"; it is a reference architecture that is a wide-scope pattern.
- `name-endpoints.py`'s description repeated a word in its example, "ABB-901 Retrieval Retrieval Service".
- `check.py`'s description implied `SKILL_DIR` must be set; it defaults to the skill the script is in.
- The skill README's usage ran the model CLI by a path relative to the skill folder and did not mention the bindings or front matter a pattern needs.

## [0.10.0] - 2026-09-30

### Added

- Composing patterns, step 6 of `SKILL.md`: a composite pattern's scenario steps run other patterns' flows through an optional Uses column, `PAT-905 S1`, or mark an open participating pattern, `TBD <name>`. It covers sketching top down with open participating patterns, composing approved patterns, the join at the participation step's Actor and Target, the composition report and the approval gate, and listing every participating pattern in Patterns Applied.
- The template's scenario table shows the optional Uses column, with a comment on how to fill it; its Patterns Applied comment asks for every participating pattern.
- `inputs.toml` declares `patternsRoot`, where participating patterns are found (unset, `outputDir` is used), and `approvedStatuses`, default Final, Approved, Active, Published.
- `publish.py` prints the composition of every composite pattern, adds it to `--json` as `composition`, and lists every composition error in full when a pattern is skipped; the approval gate fails validation like any other error.
- `check.py` reports the patterns root and the approved statuses, and fails when the installed model predates composing.
- Declared start and finish, role binding, participating patterns' regions and the call-activity marker (UML 2.5.1 ports and collaboration use, BPMN 2.0.2 call activity and start and end events): step 6 of `SKILL.md` and the template's comments cover `Start:` and `Finish:` lines under a scenario heading, a binding after the scenario key, `PAT-005 S1 (02=ABB-011)`, the `Participating patterns` layer and the `[+]` marker.
- Links from each box to its page: `SKILL.md` documents the model bindings `[model] link_site` and `link_target` and the `[[links]]` rules (`match`, `locate`, `href` with `{id}`, `{site}`, `{located}`, `{rel}`, and `target`), which make declared ids clickable in the walkthrough and in draw.io; `inputs.toml` points to them, and the template's comment says declared ids link in the walkthrough.
- `references/compose.md` and `references/links.md` hold the detail of composing and of links; `SKILL.md` summarises both and links them, so it stays within the specification's size guidance that 0.9.2 checks.
- `publish.py` renders the structure with the `Participating patterns` layer by default; `--no-regions` leaves it out, and the hand-export note names the layers to stamp.
- `examples/composite`: PAT-910 runs S1 of the knowledge-retrieval example through a binding, joining at that scenario's declared Start and Finish, and has one open participating pattern. The knowledge-retrieval example's S1 declares its Start and Finish, and its `model.json` carries them.

### Changed

- Requires `model` `^0.8.0`, the first release that reads the Uses column.

## [0.9.2] - 2026-09-30

### Added

- CI runs `skills-ref validate` on the skill, the reference validator of the [Agent Skills specification](https://agentskills.io/specification), pinned to a commit, and fails a `SKILL.md` over the specification's guidance of 500 lines or about 5,000 body tokens.
- The README has an Agent Skills conformance section: what conforming means here, and how to run the same checks locally. CONTRIBUTING lists `skills-ref validate`.

### Changed

- The README's `metadata` example shows the current version.

Nothing in the skill's behaviour changed. It already conformed: `skills-ref` reported it valid before this release, and its `SKILL.md` is 184 lines and about 3,100 body tokens.

## [0.9.1] - 2026-09-29

### Added

- `scripts/check.py`, the skill's post-install check, as DD-11 of AI-Assisted Work defines it. Run from the workspace root, it confirms `model` and `markdown-deck` are installed where an agent finds them, then runs `model doctor --skill pattern` against the workspace's `[suite.pattern]` bindings. A missing draw.io desktop is a warning. Exit 0 when all is well, 1 with one line per problem, 2 for a usage or environment error. A patch release: before 1.0.0 a minor would fall outside a dependent's `^0.9.0`, and nothing here breaks one.

## [0.9.0] - 2026-09-29

### Changed

- Follows DD-11 of AI-Assisted Work. `x-skill-requires` names its dependencies by Package URL and range: `pkg:generic/dermot-obrien/diagram-model/model ^0.7.0, pkg:generic/dermot-obrien/markdown-deck/markdown-deck ^0.6.0`. `model` 0.7.0 is the first release whose sibling discovery reads that form, so the requirement moves to `^0.7.0`.
- The skill's identifier is `pkg:generic/dermot-obrien/architecture-pattern/pattern`, and releases are tagged `pattern--v<version>`, named after the skill rather than the repository.
- The marketplace defines one package per skill: install it as `pattern@architecture-pattern`, not `architecture-pattern@architecture-pattern`. It depends on `model@diagram-model` `^0.7.0` and `markdown-deck@markdown-deck` `^0.6.0`.

## [0.8.2] - 2026-09-29

### Changed

- `ontologySchema` is described as the repository's own schema, which the skill reads as guidance, rather than a copy vendored from elsewhere. `ontologySchemaSha256` is recommended only for a schema copied from elsewhere and never edited here; for a schema the repository maintains, a pin breaks `doctor` on every edit until someone updates it, and stops the skill at step 0.

## [0.8.1] - 2026-09-29

### Changed

- The template's comments on `realises` and its references no longer name a particular capability model's rungs. They say what each reference shows, as `SKILL.md` already did, so the template carries nothing specific to the framework it came from.

## [0.8.0] - 2026-09-29

Extracted from AI-Assisted Architecture, where it was `skills/pattern`, into its own repository, https://github.com/dermot-obrien/architecture-pattern, so it can be installed and used without either framework. NOTICE records the source commits, and the history before this entry is the history of that path in AI-Assisted Architecture.

### Changed

- Depends on `model@^0.6.0`, from https://github.com/dermot-obrien/diagram-model, and `markdown-deck@^0.6.0`, from https://github.com/dermot-obrien/markdown-deck, rather than on skills that shipped with AI-Assisted Work. Nothing in either skill assumes a particular agent or IDE. For Claude Code, the architecture-pattern plugin also declares the diagram-model and markdown-deck plugins as dependencies, so installing it installs all three.
- `scripts/publish.py` finds `model` and `markdown-deck` wherever an agent installed them: any project or user skills directory of VS Code with GitHub Copilot, Cursor, Claude Code, Codex or Gemini CLI, a Claude Code plugin, or `AGENT_SKILLS_PATH`, not only beside this skill. The worked example's `run.sh` takes `MODEL` and `MARKDOWN_DECK` for the same reason.
- "Tying a pattern to capabilities" no longer names a particular capability model. `realises`, `flows` and the `cost-model` and `evidence` references are unchanged; the skill records them and a capability model that reads them decides what they are worth.
- Licensed as AI-Assisted Architecture licenses its skills: content under CC BY 4.0 and code under Apache-2.0, declared per file in `REUSE.toml`. The skill directory carries `LICENSE`, both licence texts and `NOTICE`.
- `metadata.homepage` names this repository, and `metadata.x-derived-from` names the source commit in AI-Assisted Architecture.

### Fixed

- The worked example is regenerated. Its `model.json` and the scenario layers of `components.drawio` still carried the `role_in_this_reference_architecture` column from before the rename to `pattern`, and its views had no render records. It now extracts, syncs and stamps clean, and CI checks that it stays so. Its building blocks, interfaces and patterns use invented identifiers and names, in the 900 range, so they cannot be mistaken for any real catalogue.

### Removed

- `scripts/pack-repo.py`. It assembled a standalone repository from the framework's copy; this repository is now the master.

## [0.7.1] - 2026-09-26

### Changed

- Scenario steps name their building blocks too. Actor and Target in each steps table under Scenarios are written as identifier and name, in the template, the example and the method, and `scripts/name-endpoints.py` fills them in the same way as Interfaces. The model reads only the leading identifier, so overlays, the walkthrough and validation are unchanged.

## [0.7.0] - 2026-09-26

### Added

- Interface endpoints carry names. Provider and Consumer in the Interfaces table are written as the identifier followed by the name, as Building Blocks has it, in the template, the example and the method, so the table and its deck slide read without a lookup. `scripts/name-endpoints.py <file-or-folder>` rewrites bare identifiers from the document's own Building Blocks table and reports an endpoint with no row; `--check` changes nothing and exits 1 when something would change. `publish.py` adds a note for a document that still has bare endpoints, and does not fail on it. The model reads only the leading identifier, so diagrams and validation are unchanged.

## [0.6.0] - 2026-09-26

### Added

- Optional `realises: [CAP-NNN]` front matter, with optional `flows` and `references` of type `cost-model` and `evidence`, in the template and in the skill's method. A pattern is tied to the capabilities it realises, so their rung on the definition ladder can count it: a logical pattern toward R3, a physical one with a cost model toward R4, and evidence linked from it toward R5. `aaa-rung` reads these fields. A pattern without them is unaffected.

## [0.5.0] - 2026-09-26

### Added

- draw.io desktop is optional. `publish.py --render auto|always|never`: auto (the default) renders a view only when it is missing or older than its diagram and draw.io is installed, and otherwise requires the committed view to be current; never never calls draw.io and names each view to export and stamp; always re-renders every view. A view is current when its render record matches the diagram, as `model render` or `model stamp` writes it. The walkthrough is drawn on the committed view. Requires `model` 0.5.0.
- The procedure describes exporting the Structure layer by hand from draw.io desktop or online, and stamping it.

## [0.4.1] - 2026-09-26

### Added

- `publish.py --no-deck` renders each model's views and builds its walkthrough without building a deck, so a site that builds its decks another way can regenerate every view first rather than depend on whatever was last rendered. Requires `model` 0.4.1, whose walkthrough is identical from run to run.

## [0.4.0] - 2026-09-26

### Changed

- Renamed from `reference-architecture` to `pattern`. Every architecture model is a pattern, typed by scope (`problem`, `domain`, `capability-area`, `platform`, `hosting-profile`, `epic`, as front matter `pattern_scope`) and by the abstraction `model validate` derives. A reference architecture is a wide-scope pattern and is authored the same way. The binding section is now `[suite.pattern]`, `model doctor --skill pattern` checks it, and the default identifier series is `PAT`. Breaking for a repository still binding `[suite.reference-architecture]`.

## [0.3.0] - 2026-09-26

### Changed

- A reference architecture and a pattern are described as two classes of one construct, told apart by intent and scope rather than by whether their boxes are logical building blocks or products. Any mix of boxes is allowed, and the derived abstraction that `model validate` reports is what says whether a model can be built from. Requires `model` 0.4.0.
- Scenarios are presented by the animated walkthrough. `publish.py` renders only the structure view, runs `model animate` before building the deck so an embedded walkthrough slide is current, and renders per-scenario images only with `--scenario-images`. `--no-animate` skips the walkthrough.

## [0.2.0] - 2026-09-25

### Added

- `scripts/publish.py <folder>`, which publishes every declared model in a folder: views rendered beside each document as `<stem>.svg` and `<stem>-sN.svg`, then a deck and PDF per document under `dist/<name>/`. Models that fail validation are skipped unless `--force`. `--thumbnails` passes through to `markdown-deck`.
- Guidance on local identifiers and the mapping table, on `model rename` for promotion, and on `model sync --adopt` for bringing a hand-drawn diagram into a model.

### Changed

- The procedure declares the diagram in the document's front matter, so validation and publishing find it without being told. Requires `model` 0.2.0.

## [0.1.0] - 2026-09-25

First release.

### Added

- `assets/template.md`, the reference architecture template, with each section's grounding recorded in SKILL.md rather than asserted.
- The authoring order, which is not document order: context and non-goals, then patterns, then building blocks, then interfaces, then the diagram, then scenarios. Interfaces is where the thinking happens and it usually sends you back to revise the building blocks.
- A worked example, `examples/knowledge-retrieval`, with committed inputs and outputs and a `run.sh` that regenerates every artefact.
- `inputs.toml`, declaring what this skill needs from the repository and nothing about where it lives. The repository answers in `[suite.reference-architecture]`, and `model doctor --skill reference-architecture` checks one against the other.
- A generic template. The identifier series, the deliverable code, the diagram palette and the ontology conformance statement are a house profile and now live in the consuming repository's own template, bound as `template`. A published skill should not ship one organisation's vocabulary.
- Declared dependencies on `model` and `markdown-deck`, with an explicit stop if either is absent, since no tool resolves skill-to-skill dependencies outside the Claude Code plugin route.
