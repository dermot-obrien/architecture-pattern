<!-- SPDX-License-Identifier: CC-BY-4.0 -->

# Solution architectures, ports and decision packs

Part of the `pattern` skill; [SKILL.md](../SKILL.md) summarises it.

## Controls view

Show the controls view before the Controls and Guardrails table: a slide whose tag sits just before the section's `deck:slide` tag, and an image of it between `deck:skip` tags before the table on the page. The image is the document's own `<stem>-controls.svg` (often `components-controls.svg`), composed by `publish.py` beside the document. It is not a file in this skill.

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

## Ports, and replacing a building block

A connection may name the port at each end. Add `Consumer Port` and `Provider Port` columns to Connections, beside the box each belongs to: the interface ids, `I3`, of the ABB or SBB documents. The model skill reads, draws and validates them (its SKILL.md, Ports). Ports are what make a box replaceable: when an SBB is chosen for an ABB the pattern uses, `python <model>/bin/model.py rename index.md ABB-024 SBB-024.1` replaces it in the document and the diagram, every line stays on its port, and `name-endpoints.py` refreshes the names.

Check that every port a pattern uses exists: `python <skills>/pattern/scripts/ports.py` reads each reference architecture's Connections table and the Ports (or Integration Points) table of each ABB and SBB it names, found under `[suite.architecture]` `abbDir` and `sbbDir`. It errs on a blank port where the table has the column, a port the block does not declare, a block with no document, a port used as provided on one line and required on another, and a Connections table with no port columns, and warns on a direction that contradicts the block's own declaration. `--tier 1` limits it to tier 1 documents, `--solutions` adds solution architectures. Fix an undeclared port in the pattern, or, where the block truly offers or needs that interface, add it to the block, numbered after its highest port.

`--tier N` means a delivery tier on the document's front matter `tier` (1, 2 or 3; unset means 3). A lower number is the tighter set: the check keeps documents whose tier is N or less. This is not an assessment risk tier and not a cost tier.

## Summaries and decision packs

Every building block, an ABB, an SBB or a pattern, carries a `## Summary` after its H1: an overview and at most five points of note, no tables (the architecture skill's Building Block Document Standard, section 4). On a pattern it is also the opening section, in place of a Context or Intent. It is a pull-out for generated outputs: a pattern's document never copies its building blocks' Summaries; a decision pack or report pulls them in.

`scripts/pack.mjs` holds what a decision pack needs from the documents, for a repository's own pack builder to call: `packPlan` (the participating patterns a pattern's scenarios run, its building blocks, and those decided already by an approved shared participating pattern), `blockSummary` and `roleOf` (a block's Summary and its role in the pattern), `summariesHtml` (every building block's Summary in one flowing section, each with its role and a link to its document, printed after the pattern in place of the full documents), `patternSummaryHtml` (one page for an approved shared participating pattern), and `usageOf` and `summaryPageHtml` (a block's connections, steps and controls in the pattern, for a report that wants them). It needs `marked` and `gray-matter` from the workspace and does no printing.

## Solution architectures

A solution architecture (SA, `SA-NNN`, three digits so an unpadded id such as NIST's SA-11 never matches) models one solution for one consumer. SA is to RA as SBB is to ABB: the reference architecture says how this kind of thing is built, the solution architecture how this one is. It names the RAs it realises in `primary_ra: RA-NNN` and `realises_ras: [RA-NNN, ...]`, primary first and also listed, as an SBB names `primary_abb` and `realises_abbs`; it does not use `implements`, and never realises an AP. It binds each of the RA's variation points to a choice, and its Conformance table, `| Control | Source | Disposition | Evidence | Decision |`, has exactly one row per effective control it inherits: each realised RA's Controls and Guardrails (`C-NNN`, or a local control keyed by its RA, `RA-NNN:LC-01`) plus, transitively, those of every composite the RA `composes`. Disposition is Inherited, Met, Compensated (an `LC-NN` in Decision, and Evidence) or Exception (an `ADR-NNNN` in Decision). Every SBB box must be accounted for by a realised RA: one of its boxes, an SBB realising one of its ABB boxes, or named in its Variation Points.

Composition: a composite (RA, SA, and a legacy AP) composes any building block (RA, SA, ABB, SBB), except that a legacy AP composes only AP and ABB. ABB and SBB are atomic and compose nothing. An RA may compose an SA, with a warning, since it then serves one consumer.

A paved-road agent needs only a thin SA: front matter, Reference Architectures Realised and Conformance with every row Inherited or Met, about a page. Use the shipped template (`template.py which --type solution-architecture`); file it where `register.py outdir --type solution-architecture` points. Check it with `python <skills>/pattern/scripts/conformance.py <SA>/index.md` (`--all` for every SA in the register, `--json` for findings as JSON); `conformance.py --rules-only <index.md>` checks the composition rules alone on any composite. It prints one summary line and a line per error and warning, and exits 1 on an error.
