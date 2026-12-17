---
# The portfolio signature: the continuum front matter standard says what this document is.
kind: pattern
sidebar_label: Reference Architecture Template
status: Draft
# The pattern type, as your repository binds it. A technology-specific pattern: any mix of
# solution building blocks (SBBs), products, architecture building blocks (ABBs) and local roles.
pattern_type: reference-architecture
# The architecture patterns this makes concrete, in place of a Patterns Applied section. Every
# ABB there is realised by an SBB here, or carried here as the ABB until one is chosen.
implements: [AP-NNN]
version: "0.4"
last_modified: 2026-09-26
author: "<your name>"
# Optional. The capabilities this pattern realises, so a capability model can count it as
# evidence of how far each capability has been defined. Add flows to scope it to some of a capability's flows; omit flows to
# cover all of them. Delete the lines that do not apply.
realises: [CAP-NNN]
flows: []
references:
  - { type: cost-model, path: "<path to the cost model>" }   # physical patterns: shows it can be built and costed
  - { type: evidence, path: "<path to the evaluation>" }     # physical patterns: shows it has been tried
provenance:
  origin: ai-generated
  review_state: ai-raw
---
<!-- A finished page in this form: references/exemplars/RA-951-components-in-use/index.md in the pattern skill. -->

# RA-NNN Reference Architecture Name

<!--
HOW TO USE THIS TEMPLATE
- This is the reference architecture template: technology-specific. Its boxes are any mix
  of solution building blocks (SBBs), products, architecture building blocks (ABBs) and
  local roles, realising the ABBs of the architecture patterns named in `implements`. Fill
  the cost-model and evidence references: a reference architecture is one a team builds from.
- It says WHAT is required, not HOW to build it: engineering interprets the how. Keep to
  the sections below. Configuration detail, step-by-step identity flows, operational
  checklists and lists of related links belong elsewhere or nowhere: a flow is a scenario,
  a requirement is a control, an open question or risk is a consideration.
- This file is both the pattern template and its authoring instructions, at any scope.
- Guidance lives in HTML comments, which Markdown renderers do not display. An MDX-based
  site must treat .md files as CommonMark for HTML comments to be legal (in Docusaurus,
  markdown.format 'detect'). Delete each guidance comment as you complete its section.
- Copy this file into the directory your repository binds as `outputDir`, as
  <slug>/index.md, and add your repository's standard front matter, including
  pattern_scope: problem, domain, capability-area, platform, hosting-profile or epic.
- Every architecture model is a pattern. Patterns differ by semantic type: the scope you
  author, and the abstraction model validate derives. A problem-scope pattern answers ONE
  recurring problem: write the problem, its forces and the invariant enforced into ## Summary and delete the sections marked WIDER SCOPE. What is often called a
  reference architecture is a wide-scope pattern, unless your repository binds pattern
  types that name it otherwise, such as a reference architecture for a technology-specific
  pattern of SBBs and an architecture pattern for a technology-agnostic one of ABBs.
- Boxes may be any mix of local roles (01 Gateway), catalogued logical building blocks,
  catalogued products and external context. model validate derives the abstraction from
  them: all local is conceptual, logical blocks is logical, every box a product is
  physical, anything else is mixed. Only a physical one is something a team builds from.
- Identifiers below are written as COMP-NNN for components, IF-NN for connections and
  AP-NNN for patterns. Your repository's own series come from its binding file; if it
  declares a template of its own, use that instead of this one, because a house template
  carries the series, the deliverable code and the palette that belong to the repository
  rather than to a published skill.
- Never hyperlink identifiers in body text. Write the plain identifier and its name
  together; publishing rewrites them into links.
- If your repository binds an `ontologySchema`, the section order below is what that
  schema expects: mandatory core body first, optional facets where noted. Do not remove
  a mandatory section.
- Keep it short. Tables carry the volume; prose is reserved for the architecturally
  significant minority. Unmaintained detail is the documented decay mode for this artefact
  type, so omit rather than pad.
- Deck tags: sections marked with a deck:slide tag are rendered into an HTML deck and PDF
  by the pattern skill's publisher. The tags are HTML comments and are invisible
  in the published docs page. See the companion specification for the tag vocabulary.
-->

<!-- deck:cover subtitle="One-line subtitle for the cover slide" -->

<!-- deck:slide label="Summary" -->

## Summary

<!--
MANDATORY. The pattern's one opening section, in place of a Context or Intent: up to three
short paragraphs and, optionally, a short list of key properties, then at most five points
of note. Say what the pattern is and the problem it answers (for a problem scope: the
problem, its forces and the invariant enforced; for a wider scope: the domain, platform or
epic covered and what "done" looks like), what it composes, including any reference
architecture it uses as a building block, who builds against it, and the source the design
comes from. Points of note are what a reader of another pattern must not miss: open
ADR-NNNN or CDN-NNN, building blocks still awaiting a product, known gaps.
No tables, lists of components, headings or images, and nothing that only makes sense
beside the rest of this document: the Summary is a pull-out, which decision packs and
reports on a pattern that composes this one print word for word.
-->

<!-- deck:slide label="Composition" -->

## Composition

<!--
MANDATORY. Every pattern MUST carry a diagram. A pattern with no diagram is not a pattern.

Open with a short paragraph saying what the component view shows, then place the
image after it: text first, diagram second.

Author ONE draw.io source beside this file, holding the component view on the base layer
and one layer per scenario. Export to SVG (preferred) or PNG.

  components.drawio  ->  components.svg          the component view, base layer only
  index.md + drawio  ->  scenarios.html          the animated scenario walkthrough
                                                 (model animate index.md)

Use layers, not pages, for scenario overlays. Duplicating the page regenerates every
mxCell id, so scenario arrows stop referencing the real components and every building
block appears twice to the miner.

--- MINEABLE IDENTIFIERS (mandatory) ---
Set compressed="false" on the mxfile root and untick Compressed in draw.io Preferences,
or the file is one unreadable Base64 line and nothing below works.

Every component shape carries its identifier as a custom attribute, added via Edit then
Edit Data (Ctrl+M): the catalogue identifier, or local_id for a local role such as 01.
Generating the diagram from the tables with model emit sets them for you. The attribute
wraps the shape in an object element:

    <object id="COMP-024" label="Identity Provider" component_id="COMP-024">
      <mxCell style="rounded=1;whiteSpace=wrap;html=1;" vertex="1" parent="1">
        <mxGeometry x="200" y="100" width="160" height="60" as="geometry" />
      </mxCell>
    </object>

Do NOT rely on the mxCell id as the catalogue key. draw.io regenerates it on copy, paste,
duplicate and id collision. The custom attribute is part of the cell's user object and is
cloned with it, so the identifier survives. Setting id and the identifier attribute to
the same value is deliberate: a copy-pasted shape gets a random id while keeping the
identifier, which is how the validator
detects accidental duplication.

Attribute vocabulary (the actual names come from your binding file's
`model.node_id_attrs` and `model.edge_id_attr`; these are the defaults):
  component_id      the catalogue identifier, on every component shape
  iface_id          the interface identifier, on every connector between components
  scenario          the scenario key (S1, S2, ...), on every overlay element
  step              the step number within that scenario, on every overlay element
  from / to         the endpoints a scenario arrow asserts, cross-checked against
                    the resolved source and target

Reserved names that must NOT be used as custom attributes: id, label, placeholders,
tooltip, link, linkTarget, tags, treeRoot.

--- BASE LAYER (the component view) ---
- Nodes: every building block from ## Building Blocks, plus external actors and domain
  boundaries. Overlay the applied patterns as labelled bands so the reader sees which
  pattern owns which region, and which building blocks are the connective tissue.
- Box label: line 1 bold "COMP-NNN Official Name"; line 2 the short role in THIS
  pattern. Do not invent names; use the catalogue's official name.
- Every connector is labelled with what flows and carries an iface_id. No unlabeled arrows.
- A KEY on the canvas explains colours, shapes and line semantics. A diagram without a key
  is a primary comprehension failure. model emit and model sync draw one for you, in one
  row along the bottom, naming each kind of box drawn (SBB solid, ABB dashed, local grey,
  as your binding styles them), connections, integration points and participating patterns; sync keeps
  it at the bottom as the diagram grows. A hand-made key (cells whose id starts legend-)
  is kept instead.
- Box label: generated as "COMP-NNN" above "Official Name"; add the short role in THIS
  pattern as a further line if it helps. Do not invent names; use the catalogue's.
- Colour by role, and show the same key in a small legend. Your repository's palette
  comes from the `style` section of its binding file; if it has none, any consistent
  scheme works as long as the legend explains it.
- Canvas: pageWidth about 1920, white background, no page grid.

--- SCENARIO LAYERS (one per scenario) ---
Each scenario is a named layer holding numbered badges and flow arrows drawn over the
base components. This is a UML communication diagram, which C4 calls a dynamic diagram.
- Badge: a small filled circle carrying the step number, placed on or beside the acting
  component, with scenario and step attributes.
- Flow arrow: source and target set to the real base-layer component shapes, labelled
  "N: what happens", with scenario, step, from_abb and to_abb attributes.
- Step numbers are contiguous from 1 with no gaps and no duplicates.
- One scenario per layer. Two overlays on the same boxes collide and destroy readability.

Embed the exported views under ## Composition, after its text, and in each scenario:

    ![AP-NNN components](./components.svg)
-->

<!-- deck:slide label="Building Blocks" -->

## Building Blocks

<!--
MANDATORY. At least one building block, of any kind. These are the components on the
diagram, and the table is the authoritative list the diagram is generated from and
validated against. Every row must have a shape on the base layer carrying the matching
identifier attribute, and every shape must have a row. Mix kinds freely: a catalogue
identifier where an entry exists, a local number such as 07 where it does not.

Both pattern-owned AND loose building blocks belong here. Loose ones are the connective
tissue that no single pattern owns. Mark which is which in Source.

REFERENCE ARCHITECTURE: any mix of SBBs, products, ABBs and local roles. Realises names the ABB of the
implemented architecture pattern that each one makes concrete, so every ABB there is
accounted for here. A local role is allowed where no product is chosen yet; raise it as a
consideration and cite it in Considerations.

Write prose beneath this table ONLY for the architecturally significant components, as a
### subsection each. Most components need nothing beyond the row.

Kind is physical for an SBB or product, logical for an ABB, local for a role with no
catalogue entry, and external for a box outside this pattern's scope shown for context.
The model derives the pattern's abstraction from it.

Group is optional: the role a box plays, which the diagram colours as your binding styles
it (node_group_<group> in [style]). This repository uses Runtime for the agents,
consumers and the path a call takes, and Shared control for the platform controls a call
is checked against; leave it blank for an external box. A logical box in a group is still
drawn dashed.
-->

| Building Block | Kind | Group | Role in this reference architecture | Realises | Source |
|---|---|---|---|---|---|
| SBB-NNN Official Name | physical | Shared control | What it does here, one clause | ABB-NNN Official Name | RA-NNN / loose |
| 07 Local role name | local | Runtime | A role with no product chosen yet | ABB-NNN Official Name | loose |

<!-- deck:slide label="Connections" -->

## Connections

<!--
RECOMMENDED. Every connector on the component diagram, as a row. A connection is a
consumer using an interface its provider offers, so each row names the Consumer before
the Provider; the interface is the provider's, the connection is the pair. This is the section that
makes the difference between a picture and an architecture: TOGAF requires interfaces as
one of the four minimum building-block specification items, and integration points are
the primary stability risk in any composed design.

Every row must have a connector on the base layer carrying the matching iface_id, and
every connector must have a row.

Write Consumer and Provider as the building block's identifier followed by its name, as in
Building Blocks: "COMP-NNN Official Name" or "07 Local role name", and the same for Actor
and Target in each scenario's steps. A bare identifier makes the reader, and every deck
slide of the table, look the name up. The model reads only the
leading identifier, so the name costs nothing. scripts/name-endpoints.py fills it in.

Expand to a ### subsection only for connections whose interface is externally contracted or carry
non-obvious failure semantics. For those, add: resources provided with syntax and
semantics, pre- and post-conditions, data types, variability, and rationale.

Consumer integration point and Provider integration point name the interface at each end, the I1, I2 ids of the
building block's own document, so a line attaches to an integration point rather than to the box. That
is what lets an ABB be replaced by the SBB chosen for it without rewiring: the SBB keeps
the ABB's integration point ids, so model rename index.md ABB-NNN SBB-NNN.n swaps the box and every
connection stays. Leave an integration point blank where the building block's document declares none.

Kind is optional: `secondary` for an identity, account-link or audit flow, which the
diagram draws dashed grey; leave it blank for an invocation or data flow.
-->

| Connection | Consumer | Consumer integration point | Provider | Provider integration point | Purpose | Kind | Protocol | Payload | Sync | Errors and retry | NFRs |
|---|---|---|---|---|---|---|---|---|---|---|---|
| IF-01 | 07 Local role name | | COMP-NNN Official Name | I1 | What flows and why |  | HTTPS / JSON-RPC | Schema ref | Sync | Timeout 5s, retry 3x on 503, non-retryable on 4xx | p95 200ms, 99.9% |

## Scenarios

<!--
RECOMMENDED. Two to four scenarios. The criterion is architectural relevance, not
coverage: a large number of scenarios is explicitly not the goal. Each scenario is a
numbered overlay layer on the component diagram plus a steps table, and all of them are
presented through one animated walkthrough, scenarios.html, generated by
model animate index.md. A box whose id the repository declares, a building block, a
product, a pattern, a capability, links to its page from the walkthrough when the binding
file has [[links]] rules; local ids do not. Keep the link and the deck:html slide below; give the scenario
sections no image and no slide tag of their own.

A scenario is the right form for a happy-path flow of roughly five to ten steps. It
CANNOT express branching, loops, concurrency or failure paths, because a communication
diagram has no combined fragments. If the flow has real alternatives or error handling,
use a mermaid sequenceDiagram instead and say why in one line.

Repeat the block below per scenario. Keep the heading key (S1, S2) aligned to the
scenario attribute on the draw.io layer.
-->

Step through them in the [animated scenario walkthrough](./scenarios.html): each step is numbered on the acting box, the arrow is drawn to its target and the rest of the diagram dims. It opens from disk; arrow keys step and space plays.

<!-- deck:html src="./scenarios.html" title="Scenario walkthrough" header="true" -->

### S1 Scenario name

<!-- One sentence on what this scenario proves and which quality attribute it exercises. -->

<!--
Start and Finish are OPTIONAL, and worth writing on any scenario another pattern may run.
Each goes on its own line, as a separate paragraph, before the steps table: the box's id
and name. Start is the first step's Actor; Finish is the last step's Actor or Target.

    Start: COMP-NNN Official Name

    Finish: 07 Local role name

Uses is OPTIONAL. Delete the column unless this is a composite pattern, one whose steps
run other patterns' flows. A participation step's Uses names the participating pattern's
id and scenario key, AP-NNN S1, and stands for that pattern's whole flow: its Actor is
where the flow enters, its Target where it leaves, both required, and its Connection is
optional. A role binding may follow the key, participating pattern's box = this
pattern's box: AP-NNN S1 (02=07). It is how a local box joins across patterns. Write TBD
and a name for an open participating pattern, not yet written, never with a binding; it
is reported as open, and an approved pattern cannot keep one. Leave Uses empty on every
other step. Check the composition with model composition index.md. The Uses cell is the
citation: a participating pattern needs no other listing.

A REFERENCE ARCHITECTURE AS A BUILDING BLOCK. Another reference architecture, such as a
shared governed ingress, is used here the same way: its scenarios run as participation
steps, and its boxes that this pattern's steps touch are drawn here, with the same
catalogue ids, so model sync draws a dashed region round them labelled with its id and
name, on the Participating patterns layer, included in the rendered view. Bind its local
boundary boxes to this pattern's boxes (RA-NNN S1 (01=SBB-NNN.n, 02=SBB-MMM.m)) and give
its scenarios a Start and Finish so the joins are checked. It is held as shared by
default: its building blocks are owned and approved once, elsewhere, and a decision pack
prints its summary rather than repeating them. Where this pattern deploys its own copy,
say so in an optional Patterns Applied table, | Pattern | Role in this reference
architecture | Aggregation |, with composite in Aggregation.
-->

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
| 1 | COMP-NNN Official Name | 07 Local role name | What happens | IF-01 | | |
| 2 | 07 Local role name | COMP-NNN Official Name | What the participating pattern's flow achieves | | AP-NNN S1 (02=07) | |

<!-- deck:skip -->
<!--
Prose that belongs in the document but not on the slide goes between deck:skip markers.
Use it for the detail a reader needs and an audience does not.
-->
<!-- /deck:skip -->

<!-- deck:slide label="Controls and Guardrails" -->

## Controls and Guardrails

<!-- MANDATORY. The enforceable controls this pattern establishes across
its composed patterns, and where each is enforced.

Put each control's id alone in Control and its statement in Description. Mix ids as
Building Blocks mixes them: a catalogued control's id (C-009) or one local to this pattern
(LC-01, never cited outside it); the mapping is implicit in which it is. Name the boxes and
connections the control applies to by their ids in Enforcement Point; a row that names
none applies system-wide. `model sync` draws each as a badge on the diagram's Controls
layer, and publish composes <stem>-controls.svg; give it a slide before this section, with a
deck:image tag whose src is ./components-controls.svg, with header="true" and list="Controls and Guardrails" for a strip of control names under it, placed just before this section's
deck:slide tag, and show it on the page with an image of it between deck:skip tags before
the table, so the view comes before the table and the slide is not duplicated. -->

| Control | Description | Source Standard/Policy | Enforcement Point |
|---|---|---|---|
| LC-01 | Control statement | standard_xxx / Policy | SBB-xxx.x at runtime; IF-01 |

<!-- deck:slide label="Considerations" -->

## Considerations

<!--
RECOMMENDED. What this depends on, by reference only: the considerations (CDN-NNN), including
risks, and the decisions (ADR-NNNN) this reference architecture depends on, one line each
on why it matters here. Each record carries its own state, so never write open or closed here. Never embed a decision or a risk table: raise a consideration in
the register and cite it, so it is declared once and cited everywhere.
-->

## References

<!--
OPTIONAL. Sources a reader may want beyond the document: the options paper, external
specifications. Do not list the building blocks or patterns again: their ids in the tables
and in `implements` already link to them.
-->

| Reference | Why |
|---|---|
| Options paper | The options considered and why this one was chosen |

## Revisions

| Version | Date | Description |
|---|---|---|
| 0.1 | YYYY-MM-DD | Initial draft |
