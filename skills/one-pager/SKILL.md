---
name: one-pager
description: Make a one-pager, a single 16:9 slide and PDF, for one architecture building block (ABB), solution building block (SBB) or pattern (RA, AP, SA), centred on its components diagram with the key facts beside and below it, every word picked from the block's own index.md and nothing written for it. Use when asked for a one-pager, one-page summary, single slide, placemat, executive or forum summary, or printable overview of an ABB, SBB, reference architecture or pattern, or to see what such a page would show before building it.
compatibility: Node 18+. Loads gray-matter and marked from the workspace through createRequire, and playwright (with Edge or Chrome) the same way for the PNG and PDF. This skill ships no node_modules of its own.
metadata:
  version: "0.1.0"
  status: "Draft"
  provenance: "origin: ai-generated; review_state: ai-raw"
---

# One-pager

One page for one building block or pattern: its components diagram in the middle, what it is
and its points of note beside it, its key tables beneath, and its controls, risks, decisions,
considerations and relations along the foot. It is the slide that goes in front of a forum, at
the front of a decision pack, or on a wall.

The page is **picked, never written**. Every word comes from the document: the H1, the
`deck:cover` subtitle, the `## Summary` overview and points, rows of named tables, front matter,
and identifiers the document cites. The diagram is the exported view of the document's
declared model. If the page is wrong, fix the document and rebuild; never edit the output.

## Outputs

| File | What it is |
|---|---|
| `<slug>-one-pager.html` | The page on a 1920x1080 canvas, self-contained (diagram inlined, theme inlined), opens from disk |
| `<slug>-one-pager.png` | The same page as an image, for a `deck:image` slide, chat or email |
| `<slug>-one-pager.pdf` | One 16:9 page, or A4 landscape with `--page a4` |

By default they go to `dist/one-pagers/<slug>/`, which is build output and not committed.
`--beside` writes `one-pager.*` into the document's folder instead, so the document's own deck
can carry it with `<!-- deck:html src="./one-pager.html" title="One-pager" -->`.
`--versioned` adds the version to the name (`-v0.7.0`), for a copy attached to a decision record.

## Commands

Run from the workspace root. In this repository, `npm run one-pager -- <command>` runs the copy in
`.skills/one-pager` through `tools/scripts/run-skill.mjs`.

| Command | What it does |
|---|---|
| `doctor` | The bound theme, profiles, output folder and link base, and whether marked, gray-matter and playwright resolve |
| `plan <ID or path>... [--json]` | What the page would show and where each part comes from, with warnings for anything missing. Builds nothing |
| `build <ID or path>... [--out <dir>] [--beside] [--page slide\|a4] [--no-pdf] [--no-png] [--versioned]` | Writes the outputs and reports every box whose type was shrunk or whose rows were cut to fit |

An identifier finds the folder named for it (`ABB-124` finds `ABB-124-ai-agent/`), preferring
one outside an `archive` folder; pass a path to choose between several.

## Procedure

1. **Plan.** `plan <ID>`. Read every warning: a missing `## Summary`, a panel whose section or
   column is not in the document, a diagram not yet exported.
2. **Fix the document, not the page.** A missing diagram is exported with the model skill
   (`model render`, or exported by hand and `model stamp`ed). A missing Summary is written to
   the Building Block Document Standard (an overview and at most five points). Do not add prose
   to make the page look better; if the document lacks it, the page shows its absence.
3. **Curate, if needed,** with a `one_pager` block in the document's front matter. It only
   picks; it never holds text. See [references/profiles.md](references/profiles.md).
4. **Build** and **check the fit report.** Type shrunk below about 85% or rows hidden
   (`+N more in the document`) means the page is carrying too much: pick fewer points, set a
   panel's `max`, or `hide` a panel, rather than accept small type.
5. **Look at the PNG** before reporting. Confirm each file exists and is non-empty (build checks
   this and fails otherwise).

## What a page picks, by kind

The kind is detected from front matter (`building_block.type`, `document_type: pattern`), else
from the identifier's series. The defaults are in [assets/profiles.json](assets/profiles.json).

| Kind | Panels under the diagram | Related |
|---|---|---|
| ABB | Features (id and the name before its colon), Ports (id, name, direction) | `realised_by`, `specialises`, `extends` |
| SBB | Realises (front matter: ABB and coverage), Features (first clause), Ports (id, name, direction, protocol) | `primary_abb`, `realises_abbs` |
| Pattern (RA, AP, SA) | Building blocks (block and relationship), Scenarios (their headings), Variation points (variation and binding) | `composes`, `composed_by`, `implements`, `primary_ra`, `realises_ras`, `realises` |

No kind shows count tiles by default; the panels and the foot already show what is there. A
repository that wants them binds a profile with `stats` (references/profiles.md).

Every kind: the overview is the first three sentences of the Summary's first paragraph; points
of note are the Summary's bullets (at most five); the foot lists the Controls and Guardrails
and Risks tables' ids, and every `ADR-NNNN` and `CDN-NNN` the document cites outside its
Revisions and References. A document whose `provenance.review_state` is `ai-raw` or `curated-ai`
says so in the header, because a one-pager travels without its document.

## Bindings

`[suite.one-pager]` in `.agents/skill-bindings.toml`, all optional, paths relative to that file
(the contract is [inputs.toml](inputs.toml)):

| Key | Default | Used for |
|---|---|---|
| `outputDir` | `dist/one-pagers` at the workspace root | Where `build` writes without `--out` or `--beside` |
| `theme` | `[suite.markdown-deck] theme` | A deck theme's CSS custom properties, so a one-pager matches the decks |
| `profiles` | the skill's defaults | A JSON file that adds or replaces kinds, chips and limits |
| `roots` | the workspace root | Comma-separated folders an identifier is looked for in |
| `linkBase` | none | The published site, so the footer's source links to the block's page |

## Rules that are easy to get wrong

- Never type content into the HTML, or into `one_pager`. If the page needs words the document
  lacks, the document is incomplete; say so.
- Never re-render a diagram to suit the page. The page shows the committed view; a stale view is
  the model skill's to refresh.
- The page is a picture of the document at one version. Rebuild it after the document changes;
  a copy attached to a decision is built `--versioned`.
- `status` and `provenance` are shown as they are. The page never claims a block is endorsed or
  approved.

## Reporting back

Give the paths written, the fit report (any box shrunk or cut), every warning, and the kind
detected. Say if the diagram was missing. Never report a PDF or PNG without checking it exists
and is non-empty.
