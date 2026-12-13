<!-- SPDX-License-Identifier: CC-BY-4.0 -->

# Exemplars

The [examples](examples.md) teach the skill one feature at a time. The exemplars show what a finished pattern looks like: two pages from one catalogue, an architecture pattern and a reference architecture, each with its diagram, its risks and controls views and its animated walkthrough. When you write or revise a pattern, put it beside the matching exemplar and compare the sections, the tables and their columns, and the views.

They ship with the skill in [skills/pattern/references/exemplars](../skills/pattern/references/exemplars/README.md), with the [bindings](../skills/pattern/references/exemplars/model.toml) they were generated and validated with.

| Exemplar | Type | Start from it for |
|---|---|---|
| [AP-951 Dispatch](../skills/pattern/references/exemplars/AP-951-dispatch/index.md) | Architecture pattern | A pattern over ABBs, some of them already realised by SBBs: nine building blocks, ten connections, one scenario, three local risks and four controls |
| [RA-951 Components in use](../skills/pattern/references/exemplars/RA-951-components-in-use/index.md) | Reference architecture | A pattern over chosen products, with the evidence for each control |

## AP-951 Dispatch

![AP-951 Dispatch: the Structure layer](../skills/pattern/references/exemplars/AP-951-dispatch/components.svg)

The boxes are coloured by group: Runtime for the blocks that do the work, Shared control for the blocks that decide what the work may do. A box drawn dashed is logical, an ABB with no SBB selected yet; a solid box is physical. Each line runs from the consumer's integration point to the provider's, and its label is the connection's payload. The [walkthrough](../skills/pattern/references/exemplars/AP-951-dispatch/scenarios.html) steps through scenario S1 on the same diagram.

## The form, section by section

| Section | What the exemplars do |
|---|---|
| Summary | Three or four sentences, then numbered points of note. The components view sits straight after it, between `deck:skip` tags, so a decision pack that pulls the Summary gets prose only |
| Composition | One paragraph on how the building blocks fit together, and what is left out |
| Patterns Applied | AP-951 only: the narrower patterns it applies, each with its role. A reference architecture names the patterns it makes concrete in `implements` instead |
| Building Blocks | Each block with its kind (logical or physical), its group (Runtime or Shared control) and its role, and on RA-951 the ABB each SBB realises |
| Connections | One row per connection, naming the consumer and provider and the integration point at each end by the id on that block's page, with purpose, kind, protocol, payload, sync, errors and retry, and NFRs. The integration point columns are what attach a line to a port rather than to a box |
| Scenarios | Each scenario as numbered steps that cite the connection they use, with a link to `scenarios.html` |
| Risks | Local risks (`LR-NN`), each naming where it arises, the catalogue risk it comes from and the controls that treat it. The risks view sits before the table |
| Controls and Guardrails | Catalogue controls, each with its enforcement point and the risks it mitigates; RA-951 adds the evidence found. The controls view sits before the table. A risk with no control, or a control that mitigates none of the listed risks, is stated on the page as a gap |
| Additional Information | Context the tables do not carry |
| References, Revisions | Sources, and a dated row per version |

An integration point is offered where a pattern names its block as the provider of a connection, and needed where it names the block as the consumer; the building block's own page holds the same direction. That is what keeps the pattern and its blocks' pages in step.

## Using the form in your repository

Copy the `[model]`, `[[markdown.tables]]`, `[markdown.scenarios]`, `[markdown.controls]`, `[markdown.risks]` and `[style]` entries of the exemplars' [`model.toml`](../skills/pattern/references/exemplars/model.toml) into your `.agents/skill-bindings.toml`, then write each pattern in this form and generate its outputs as the [everyday workflow](workflow.md) describes: `emit` the first time, `sync` after that, then `validate`, `render`, `risks-view`, `controls-view` and `animate`. The style entries name palette roles for the group colours and set the key's labels. To draw in your organisation's colours, keep a palette file in the form of [assets/palette.toml](../skills/pattern/assets/palette.toml) beside your binding and name it in `[palette] file`; the skill and its exemplars carry none.

To check an exemplar agrees with its diagram, from its folder:

```
python <skills>/model/bin/model.py validate index.md --against components.drawio
```

The exemplars describe an invented task dispatcher; the content is illustrative and the form is what to copy. Links to pages not shipped here are kept as plain text. The architecture skill of [architecture-continuum](https://github.com/dermot-obrien/architecture-continuum) ships the same two pages with the building blocks they use, ABB-002 and SBB-001, as its building-block exemplars.
