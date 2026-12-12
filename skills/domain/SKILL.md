---
name: domain
description: Author and keep a domain, the technology view of a capability, as a composable model of the building blocks that take part in it and how they interact. One domain per capability area and per capability, mirroring the capability tree; each owns the building blocks its capability realises as Primary, consumes the rest through other domains' ports, and rolls up its child domains. Generates the domain document's derived tables, the C4-aligned views (system context, container, system landscape, dynamic) from the one model, a domain register, and checks containment, alignment and ports. Use when asked to create, scaffold, build or check a domain, to show what a capability area or capability is built from technically, which building blocks a domain owns or consumes, what a domain provides or requires, to draw a domain's context or container view, or to replace hand-drawn C4 diagrams with views generated from the model.
compatibility: Python 3.11+. Imports the model skill from diagram-model. Install that skill wherever the agent reads skills, or set MODEL_SKILL_DIR.
metadata:
  version: "0.1.0"
  status: "Draft"
  provenance: "origin: ai-generated; review_state: ai-raw"
  x-skill-requires: "pkg:generic/dermot-obrien/diagram-model/model ^0.12.0"
---

# Domain

A **domain** is the technology view of a capability: which building blocks take part in
delivering it and how they interact. A capability also says who does the work, how and how
well (people, process, organisation, maturity); a domain says nothing about those and links to
the capability for them. There is one domain per capability, so the domain tree mirrors the
capability tree: a capability area's domain is composed of its capabilities' domains, to any
depth.

A domain is a model in the sense of the `model` and `pattern` skills. It has a Building Blocks
table, Connections, Scenarios and Controls, its document is the model and the deck, and its
diagram is validated against it. It adds four things to a model:

| Adds | What it is | Authored or derived |
|---|---|---|
| Alignment | The one capability it realises (`domain.realises`) and its parent domain | Declared once; checked against the capability tree |
| Containment | The building blocks it **owns** (realised Primary by its capability, belonging to no other domain) and those it **consumes** (owned elsewhere) | Derived from the capabilities' realisation tables, rolled up from child domains |
| Ports | The interfaces it **provides** at its boundary (UML provided ports) and those it **requires** | Provided: authored where the part lives, delegated up when used from outside. Required: derived, never authored |
| Composition | Its child domains (Domains table, front matter `contains`) and the domains it depends on (`consumes`) | Derived |

The method, the derivation rules and the C4 mapping are in
[references/standard-domain.md](references/standard-domain.md); read it before authoring a
domain. The authoring flow is [references/flow-domain.md](references/flow-domain.md).

## Binding

The skill carries no layout. `[suite.domain]` in `.agents/skill-bindings.toml` says where
domain documents live, which catalogues make up the capability tree, where each capability's
realisation table is, and which building-block catalogues to read. The keys are declared in
[inputs.toml](inputs.toml). It builds on the `model` skill, found beside it, under
`.agents/skills`, or at `MODEL_SKILL_DIR`.

## Commands

Run from the workspace root: `python <skill>/scripts/domain.py <command>`.

| Command | What it does |
|---|---|
| `doctor` | The binding, the size of the tree, and the findings by rule |
| `tree [ID] [--json] [--depth N]` | The domain tree: what each domain owns, consumes, provides and requires. An ID is a domain or a capability id |
| `scaffold ID... \| --scope S` | Creates a domain document from the template, in the folder the capability tree gives it; never overwrites |
| `build [ID...] [--check]` | Rewrites the generated blocks and the front matter (`contains`, `consumes`, `realises_capabilities`) of authored domain documents. `--check` exits 1 when any is behind |
| `views ID... [--render] [--relayout]` | Writes `domain.drawio` (Structure, Domains, one layer per scenario, Controls) and `context.drawio`; an existing `domain.drawio` is synced, keeping its arrangement. `--render` exports `structure.svg` and `context.svg` with `model render` |
| `check [ID...] [--strict] [-v]` | Holds the tree and its documents to the rules; exits 1 on an error (or a warning with `--strict`) |
| `register [--check]` | Writes the domain register: every domain, implicit ones included |

After `build` and `views`, validate the document against its diagram as for any model:
`python <model>/bin/model.py validate <doc>`.

## Implicit and authored domains

Every capability has a domain, whether or not it has a document. An **implicit** domain is
derived entirely from the registers: its capability, the capability's realisation table and the
building-block catalogues. It appears in its parent's Domains table, the register and the tree.
A capability **earns** an authored document when it needs what only an author can say: its
boundary, its ports, connections between its blocks, scenarios or controls. Do not scaffold a
document for every capability.

## Authoring a domain

1. `scaffold <capability or domain id>`, then `build <id>`, to fill the derived tables.
2. Write the Summary and the Boundary. Every out-of-scope line names the domain that owns it.
3. Add actors and external systems to the authored Building Blocks table, `Kind` `actor` or
   `external`. Owned and consumed blocks are never authored: fix the capability's realisation
   table instead.
4. Author **Ports**, Provided, on the domain whose block is the port's part, normally a leaf.
   Consumers are domain ids (a capability id is read as its domain). The parent exposes the
   port automatically when a consumer lies outside it; the consumer's Required table fills in.
5. Author **Connections** between this domain's boxes. A parent authors only connections that
   cross between child domains, and each must use a port the provider's child provides
   (`cross_child_without_port`).
6. Write Scenarios (a step may `Use` a child domain's scenario, or a pattern's, exactly as in a
   composite pattern), then Controls and Guardrails, then Patterns Applied.
7. `build`, `views <id> --render`, `check <id>`, then `model validate`.

## Rules

| Rule | Default | When |
|---|---|---|
| `domain_unaligned` | error | A document declares a domain id the capability tree has no capability for, or sits where another domain belongs |
| `domain_realises_mismatch`, `domain_parent_mismatch` | error | A document's declared capability or parent disagrees with the tree |
| `abb_owned_twice` | error | A building block is realised Primary by two capabilities; it belongs to exactly one domain |
| `abb_unowned` | warn | A catalogued block no capability realises Primary (blocks that realise another block are exempt) |
| `abb_area_drift` | warn | The block catalogue's area column names a different top-level domain from the one that owns it |
| `port_part_missing` | error | A port's part is not owned by the domain providing it |
| `port_consumer_unknown`, `port_unconsumed` | warn | A port names a consumer that is not a domain, or none |
| `connection_endpoint_unknown` | error | An authored connection names a box the domain does not have |
| `cross_child_without_port` | warn | A parent's connection crosses child domains with no port behind it |
| `consumed_without_port` | info | A consumed block that no port of its owner exposes |
| `domain_empty` | info | A leaf domain that owns nothing |
| `block_missing` | warn | A document lacks the markers for a generated block |
| `document_stale` | error | `check` only: generated blocks are behind the registers |

A repository sets any severity, or `off`, under `[suite.domain.rules]`.

## Views and C4

C4 is kept as semantics, not as hand-drawn diagrams. Each view is a layer generated from the
one model, and carries a `viewpoint` attribute naming the C4 view it is:

| View | C4 | Where |
|---|---|---|
| Context | System context (level 1): the domain as one system, its actors, and the domains it provides ports to and requires ports from | `context.drawio` |
| Structure | Container (level 2): owned blocks as containers (an ABB a logical container, an SBB a physical one), consumed blocks, connections | `domain.drawio`, layer Structure |
| Domains | System landscape: a region per child domain, and per domain consumed from | `domain.drawio`, layer Domains |
| S1, S2 ... | Dynamic | `domain.drawio`, one layer per scenario |
| Components | Component (level 3) | The page of each building block, not repeated here |

A new `domain.drawio` is laid out on a grid: actors down the left, the domain's own child
domains in rows, the domains it consumes from in a band beneath. After that, `views` brings the
diagram into step with the document through the model skill's `sync`, keeping where every box
is, and redraws the Domains regions round the boxes wherever they now sit; arrange the
Structure layer in draw.io and it stays arranged. `--relayout` lays it out afresh.
`context.drawio` is always regenerated.

## Relationship to other constructs

- **Capability**: the domain realises it; maturity, stage, people and process stay there.
- **Bounded context**: a solution-space boundary (team, ubiquitous language, deployables). It
  *realises* one or more domains and owns services, not building blocks.
- **Pattern and reference architecture**: run inside a domain or across domains; listed under
  Patterns Applied, and a domain scenario may run one through `Uses`.
- **Platform**: owns and funds; a domain does not record ownership.
- **Composition lock**: the `composition` skill reads a domain's `contains` and `consumes`
  front matter, which this skill keeps current.

See [UPSTREAM.md](UPSTREAM.md) for where each part of this skill is to land in the upstream
skill repositories.
