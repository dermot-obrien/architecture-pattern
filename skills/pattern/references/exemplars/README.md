<!-- SPDX-License-Identifier: CC-BY-4.0 -->

# Exemplars

Two finished patterns in the current form, to compare a new or revised architecture pattern or reference architecture against: its section order, its tables and their columns, its diagram, its views and its walkthrough. Each folder holds the page and everything generated from it, so it is also the shape of a finished pattern folder. [docs/exemplars.md](../../../../docs/exemplars.md) walks through them.

| Exemplar | Type | Shows |
|---|---|---|
| [AP-951 Dispatch](AP-951-dispatch/index.md) | Architecture pattern | Summary with points of note, Composition, building blocks with their kind (logical ABB or physical SBB) and group (Runtime or Shared control), connections that name the integration point at each end, a scenario, local risks with where they arise, and controls with their enforcement points and the risks they mitigate |
| [RA-951 Components in use](RA-951-components-in-use/index.md) | Reference architecture | The same form at system scope, with the evidence for each control |

| File | Made by | What it is |
|---|---|---|
| `index.md` | Written | The page: the document, the model and the deck in one |
| `components.drawio` | `model emit`, then `sync` | The diagram, with Structure, Risks, Controls and scenario layers |
| `components.svg` | `model render` | The Structure layer, shown under the Summary |
| `components-risks.svg`, `components-controls.svg` | `model risks-view`, `controls-view` | The diagram with risk and control badges, shown before the Risks and the Controls and Guardrails tables |
| `scenarios.html` | `model animate` | The animated walkthrough of the scenarios |
| [`model.toml`](model.toml) | Written | The bindings both were generated and validated with, and the palette they are drawn in |

To check one agrees with its diagram, from its folder:

```
python <skills>/model/bin/model.py validate index.md --against components.drawio
```

They describe an invented task dispatcher: the content is illustrative, the form is what to copy. Links to pages not shipped here are kept as plain text. They are drawn in the skill's neutral palette, [assets/palette.toml](../../assets/palette.toml), which `model.toml` names in `[palette] file`; the groups' styles name palette roles (`fillColor={primary_fill}`), so a repository draws the same diagrams in its own colours by naming its own palette file. The architecture skill of architecture-continuum ships the same two pages with the building blocks they use, ABB-952 and SBB-951.
