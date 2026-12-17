---
# The portfolio signature: the continuum front matter standard says what this document is.
kind: pattern
title: "SA-NNN Solution Name for <consumer>"
sidebar_label: "SA-NNN <short name>"
document_type: pattern
# A solution architecture: the technology-specific model of ONE solution for ONE consumer.
# SA is to RA as SBB is to ABB: the reference architecture says how this kind of thing is
# built, the solution architecture says how this one is built.
pattern_type: solution-architecture
# application (one agent or AI application and its integrations), platform or epic.
pattern_scope: application
# The reference architectures this solution realises, as an SBB names primary_abb and
# realises_abbs. primary_ra is the one it is mainly an instance of, and is listed again,
# first, in realises_ras. Every target is an RA-NNN; an SA never realises an AP.
primary_ra: RA-NNN
realises_ras: [RA-NNN]
# Optional. Building blocks drawn as one collapsed box with drill-in: another RA or SA, such
# as the platform RA the solution runs on, where it is not already reached through
# realises_ras. ABBs and SBBs go in the Building Blocks table, not here.
composes: []
status: Draft
version: "0.1"
last_modified: YYYY-MM-DD
author: "<your name>"
provenance:
  origin: ai-generated
  review_state: ai-raw
solution_architecture:
  id: SA-NNN
  work_item: WI-NNN                # or epic: EP-NNN
  agent_register_ids: []           # the agent register entries this solution covers
  lifecycle_stage: Draft
model:
  diagram: components.drawio
deck_publish: true
deck_id: sa-nnn-solution-name
---

# SA-NNN Solution Name for <consumer>

<!--
HOW TO USE THIS TEMPLATE
- A solution architecture (SA) is one solution, for one consumer, built by realising one or
  more reference architectures (RA). It does not restate the RA: it says which RA, which of
  the RA's scenarios it runs, which choice it makes at each of the RA's variation points,
  and what it does about every control the RA sets.
- THIN SA. A paved-road solution with no variation needs only the front matter, Reference
  Architectures Realised and Conformance, with every row Inherited or Met. Delete every
  other section. That is about one page, which keeps "every production solution has an SA"
  cheap.
- A fuller SA adds the boxes the solution brings beyond its RAs (Building Blocks,
  Connections), the flows that differ (Scenarios), controls of its own, and where it runs.
- Composition. An SA may compose any building block: RA, SA, ABB or SBB. Every box must be
  accounted for by a realised RA: it is in that RA's Building Blocks (directly or through
  what the RA composes), or it is an SBB realising an ABB box of that RA, or the RA names
  it under Variation Points. Anything else is a departure the RA does not cover.
- Check it with `python <skills>/pattern/scripts/conformance.py index.md`.
- Never hyperlink identifiers in body text; publishing links them. Cite CDN-NNN and
  ADR-NNNN; never write free-text open decisions. Delete each guidance comment as you go.
-->

<!-- deck:cover subtitle="One-line subtitle for the cover slide" -->

<!-- deck:slide label="Summary" -->

## Summary

<!--
MANDATORY in a full SA, optional in a thin one. Up to three short paragraphs: the consumer
(team, business unit), the business outcome or use case (UC-NNN) it serves, what the
solution does, and which RA it realises on which platform. No tables or images.
-->

### Non-Goals

<!-- What this solution deliberately does not do, one line each. -->

- <what is out of scope>

<!-- deck:slide label="Reference Architectures Realised" -->

## Reference Architectures Realised

<!--
MANDATORY, also in a thin SA. One row per RA in realises_ras, primary first. Scenarios used
are the RA's scenario keys this solution runs (S1, S2). Variation points chosen binds each
of the RA's Variation Points to this solution's choice: "Knowledge source = SBB-NNN".
-->

| Reference architecture | Scenarios used | Variation points chosen |
|---|---|---|
| RA-NNN Official Name | S1, S2 | <variation point> = <choice> |

<!-- deck:slide label="Composition" -->

## Composition

<!--
RECOMMENDED in a full SA. A short paragraph, then the component view. A realised or composed
RA is drawn as one collapsed box with drill-in, or as the region its boxes occupy; every
box the solution adds is drawn in full. Generate the diagram from the tables with model emit,
then keep it in step with model sync.

    ![SA-NNN components](./components.svg)
-->

<!-- deck:slide label="Building Blocks" -->

## Building Blocks

<!--
The boxes on the diagram. Mostly SBBs: once composites are expanded, every box of an SA is
physical, and an ABB left here is an open choice to close (cite its CDN-NNN or ADR-NNNN).
Kind is physical for an SBB or product, logical for an ABB, local for a role with no
catalogue entry, and external for context. Relationship says how the box relates to the
realised RA: "as RA-NNN", "realises ABB-NNN of RA-NNN", or "variation point <name> of RA-NNN".
-->

| Building Block | Kind | Group | Role in this pattern | Relationship |
|---|---|---|---|---|
| SBB-NNN Official Name | physical |  | What it does in this solution, one clause | as RA-NNN |

<!-- deck:slide label="Connections" -->

## Connections

<!-- RECOMMENDED where the solution adds connections beyond its RAs. As for an RA. -->

| Connection | Consumer | Provider | Purpose | Kind |
|---|---|---|---|---|
| IF-01 | SBB-NNN Official Name | SBB-MMM Official Name | What flows and why |  |

## Scenarios

<!--
RECOMMENDED where the solution's flows differ from its RAs'. A step that an RA scenario
already covers runs it through Uses (RA-NNN S2) rather than repeating it: its Actor is where
the RA's flow enters and its Target where it leaves.
-->

Step through them in the [animated scenario walkthrough](./scenarios.html).

<!-- deck:html src="./scenarios.html" title="Scenario walkthrough" header="true" -->

### S1 Scenario name

<!-- One sentence on what this scenario proves. -->

<!--
Needs is optional. A cell is the architecture building block that step needs, ABB-NNN,
or empty when the step names no block yet. The context that owns the step is not a
column. It is the part_of of the block in Needs. Where Needs is empty, there is no
context to show.

Follows is optional. On its own line before this table, UC-NNN/S1 names the use case
scenario this scenario realises. python scripts/scenario.py check warns when a step's
Needs block is not among the building blocks that use case scenario names. When Follows
is absent, or that scenario names no blocks, the check stays silent.
-->

| Step | Actor | Target | Action | Connection | Uses | Needs |
|---:|---|---|---|---|---|---|
| 1 | SBB-NNN Official Name | SBB-MMM Official Name | What happens | IF-01 | | |
| 2 | SBB-MMM Official Name | SBB-NNN Official Name | What the RA's flow achieves | | RA-NNN S2 | |

<!-- deck:slide label="Conformance" -->

## Conformance

<!--
MANDATORY, also in a thin SA. Exactly one row per effective control of the realised RAs:
each RA's own Controls and Guardrails, plus, transitively, those of every RA it composes.
A catalogued control is its id (C-NNN); a local control is keyed by its RA (RA-NNN:LC-01).
Source is the RA the control comes from.

Disposition is one of:
  Inherited    the platform or a composed RA enforces it; this solution does nothing extra
  Met          this solution meets it as the RA states; Evidence says how
  Compensated  met another way; Decision names the LC-NN of the compensating control in
               Controls and Guardrails below, and Evidence says how it is shown
  Exception    not met; Decision names the ADR-NNNN that accepts the exception
-->

| Control | Source | Disposition | Evidence | Decision |
|---|---|---|---|---|
| C-NNN | RA-NNN | Inherited | | |
| RA-NNN:LC-01 | RA-NNN | Met | <test, configuration or review that shows it> | |

<!-- deck:slide label="Controls and Guardrails" -->

## Controls and Guardrails

<!--
OPTIONAL. Only the controls this solution adds beyond its RAs, including any compensating
control a Conformance row cites. Ids as in an RA: a catalogued C-NNN or a local LC-NN.
Applies is all, tier>=N, zone<=N or variant:<name>.
-->

| Control | Description | Enforcement point | Applies |
|---|---|---|---|
| LC-01 | Control statement | SBB-NNN at runtime; IF-01 | all |

## Deployment and Environments

<!-- OPTIONAL. Accounts, tenants, environments and promotion path, one row each. -->

| Environment | Account or tenant | Notes |
|---|---|---|
| Production | <account or tenant> | |

## Considerations

<!-- RECOMMENDED. The CDN-NNN and ADR-NNNN this solution depends on, one line each on why. -->

## References

| Reference | Why |
|---|---|
| <source> | <why a reader wants it> |

## Revisions

| Version | Date | Description |
|---|---|---|
| 0.1 | YYYY-MM-DD | Initial draft |
