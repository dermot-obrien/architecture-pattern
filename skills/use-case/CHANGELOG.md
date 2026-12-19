<!-- SPDX-License-Identifier: CC-BY-4.0 -->

# Changelog

## [0.6.1] - 2026-12-20

### Fixed

- The uc-900 example is synced again with model 0.14.2 and its view re-rendered from the Structure layer, which now shows the generated key panel the diagram already carried.

## [0.6.0] - 2026-12-17

### Added

- Optional front matter `value_stream` and `value_stream_stage`. A use case may name the value stream it sits on and the stage of that stream. The reader accepts each when it is present and ignores a document that omits either or both.
- A lean canvas, `lean-canvas.html`, written beside a use case when it is published. One page, generated from the document: who it is for, the value stream stage, the steps, and the building block each step needs. A capability area canvas is not part of this skill: it has no capability-area document.

## [0.5.0] - 2026-12-17

### Added

- An optional Needs column on the scenario step table. A cell is the architecture building block that step needs (`ABB-NNN`), or empty when the step names no block yet. Context, platform, layer and solution building block are read from that block and are not columns: the context is that block's `part_of`, the platform is the one whose `contains_bounded_contexts` includes that context, the layer is that platform's layer, and the solution building blocks are those whose `realises` lists the block. The same value is the continuum front matter `steps[].needs` for that scenario and step number (S1 is the main success scenario). A table without a Needs column stays valid.

## [0.4.1] - 2026-10-28

### Changed

- Requires pattern ^0.15.0, whose collaboration template reads with the same Participants and Interactions bindings as a use case.

## [0.4.0] - 2026-10-28

### Changed

- The template, and the worked example, carry `kind: use-case`, the signature by which the portfolio skill finds a use case. `document_type: use-case` stays for tools that read it.
- Requires pattern ^0.14.0, whose templates carry `kind: pattern`.

## [0.3.2] - 2026-10-28

### Changed

- `realised_by` may name solution designs (`SD-NNN`) as well as architecture patterns and reference architectures, now that the pattern skill 0.13.0 ships a solution design template. Requires pattern ^0.13.0.

## [0.3.1] - 2026-10-17

### Changed

- `realised_by` names architecture patterns (`AP-NNN`) and reference architectures (`RA-NNN`), the two series the pattern skill 0.12.0 mints; the retired `PAT-NNN` is gone from the template and the skill text.

## [0.3.0] - 2026-10-15

### Changed

- `outputDir` is optional. Unset, endorsed use cases go in `use-cases/` at the repository root; `register.py --suite use-case outdir` prints the folder in use with a note when it is the default, which the agent passes on once, and `check.py` prints the same note.

- An endorsed use case is numbered and registered with the pattern skill's `register.py --suite use-case`. `register` may be the same file as `[suite.pattern] register`, with `type` `use-case`, and its identifier column is `id` when it has one.
- Requires pattern ^0.11.0 and model ^0.9.0.

## [0.2.0] - 2026-10-02

### Added

- Local and endorsed use cases. A use case starts local to its container, such as an epic, with an identifier scoped to it (`{container}-UC{n}` by default), and takes a registered identifier from `idSeries` only when endorsed. New optional bindings `register` (whose `slug` column, if any, names an endorsed folder), `localDir` and `localIdFormat`; `outputDir` now holds endorsed use cases. A procedure for endorsing a local use case, and `former_ids` in the template's front matter.
- `references/terms.md`: the definitions of use case, actor, subject, scenario, main success scenario, extension, formality, goal level, and use-case stories and slices, with their sources in UML 2.5.1, Jacobson, Booch and Rumbaugh, Kruchten, Cockburn and Use-Case 2.0.

### Changed

- The terms follow UML and the Unified Process: a use case has scenarios, S1 is the main success scenario and S2 onwards are alternative or extension scenarios. The template and the example call S1 the main success scenario.

## [0.1.0] - 2026-10-02, not released

### Added

- The `use-case` skill: a use case as one Markdown document that is also the model and the deck. Its Participants, Interactions and main flow (S1) generate the draw.io diagram and the animated walkthrough; its tagged sections build the deck. It is published with the `pattern` skill's `publish.py`, which it declares as a dependency with `model` and `markdown-deck`.
- `assets/template.md`: the one sentence, Participants, Interactions, Scenarios, what it returns, scope, data, systems, dependencies, measures, risks, open decisions, the next step and a catalogue mapping, each with guidance.
- `inputs.toml`: `[suite.use-case]` bindings `outputDir` (required), `template` and `idSeries` (default `UC`).
- `scripts/check.py`: the post-install check, which finds `pattern`, `model` and `markdown-deck` and runs `model doctor --skill use-case`.
- `examples/uc-900`: a worked example with its binding, diagram, view, walkthrough and model, checked by CI.
