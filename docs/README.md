<!-- SPDX-License-Identifier: CC-BY-4.0 -->

# Documentation

Documentation for the `pattern` skill, the `use-case` skill that publishes with it, the `convert` skill that brings existing material into either, and the `composition`, `one-pager`, `domain` and `decision-pack` skills. Start with the quick start; the rest is reference.

| Page | For |
|---|---|
| [Architect's guide](architect-guide.md) | The minimum for an architect: install the three skills, edit a pattern or reference architecture and its draw.io diagram, check it, and publish its page, walkthrough, slides and PDF locally |
| [Quick start](quick-start.md) | Install the three skills and go from an empty folder to a published pattern and a composite pattern, in about ten minutes |
| [Concepts](concepts.md) | What a pattern is, and the ideas behind the tables, the diagram, the walkthrough and the deck |
| [Everyday workflow](workflow.md) | Authoring, arranging and syncing diagrams, adopting a hand-drawn diagram, promoting local ids, working without draw.io, publishing, CI |
| [Composing patterns](composing.md) | The Uses column, Start and Finish, role bindings, where participating patterns are found, the approval gate, the diagram's regions and the walkthrough's drill-in |
| [Configuration](configuration.md) | Every binding key, front matter key and environment variable, with type, default, precedence and an example |
| [Commands](commands.md) | Every script and flag in this repository, and the `model` and `markdown-deck` commands a pattern uses |
| [Troubleshooting](troubleshooting.md) | Each error and warning message, and its fix |
| [Examples](examples.md) | The worked examples and what each shows |
| [Exemplars](exemplars.md) | Two finished patterns, an architecture pattern and a reference architecture, to compare your own against: the form section by section, the diagram's groups and integration points, and the bindings to copy |
| [Use cases](use-cases.md) | The `use-case` skill: what it needs, binding it, writing a use case, adapting the template, its worked example |
| [Converting](converting.md) | The `convert` skill: turning existing diagrams (draw.io, SVG, PNG) and their notes into architecture patterns, reference architectures, use cases or collaborations, and archiving the originals |
| [Cross-references](cross-references.md) | The `cross-reference` skill: referring to another catalogue's identifiers, the registers, checks, and the Docusaurus plugins |
| [The portfolio](portfolio.md) | The `portfolio` and `draft` skills: the front matter signature, the inventory page, tagging and archiving, backlogs and placeholders, drafting from research, and a guide to cleaning out a repository |
| [Composition](../skills/composition/SKILL.md) | The `composition` skill: locks, drift, the bill of architecture and decision packs. It loads `gray-matter` and `marked` from the workspace |
| [One-pager](../skills/one-pager/SKILL.md) | The `one-pager` skill: one slide and PDF from a building block or pattern. It loads `gray-matter` and `marked` from the workspace |
| [Decision packs](decision-packs.md) | The `decision-pack` skill: an auditable A4 decision pack with a frozen source snapshot and checksums, styled and stamped from the workspace's bindings |
| [Domain](../skills/domain/SKILL.md) | The `domain` skill: the technology view of a capability. It imports the `model` skill |

The skill itself, what an agent reads, is [skills/pattern/SKILL.md](../skills/pattern/SKILL.md), with detail in [references/compose.md](../skills/pattern/references/compose.md) and [references/links.md](../skills/pattern/references/links.md).

The two skills `pattern` depends on have their own documentation: [diagram-model](https://github.com/dermot-obrien/diagram-model) for the `model` skill, and [markdown-deck](https://github.com/dermot-obrien/markdown-deck).
