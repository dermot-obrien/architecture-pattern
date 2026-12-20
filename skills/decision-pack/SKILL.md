---
name: decision-pack
description: Build and verify an auditable decision pack for an architecture forum, an A4 landscape PDF with a frozen source snapshot and checksums, from a decision brief and a bill of architecture kept beside it. Prints the cover and contents, the brief, the focal building blocks in full, a summary card for every supporting block, and a verification appendix; stamps every page with the pack, its classification and its digests; embeds the bill in the PDF; pins a companion pack's record; and checks later whether the record is intact and whether the catalogue has moved on since. Style comes from the repository's deck theme and its organisational context from its bindings. Use when asked to build, rebuild, freeze, archive or verify a decision pack or endorsement pack, to prepare one for a forum, or to check a pack against its sources.
compatibility: Python 3.11+ with PyMuPDF, markdown, beautifulsoup4 and PyYAML (pip install pymupdf markdown beautifulsoup4 pyyaml), and Chrome, Chromium or Edge for printing.
metadata:
  version: "0.1.1"
  status: "Draft"
  provenance: "origin: ai-generated; review_state: ai-raw"
---

# Decision pack

A decision pack is the record a forum decides on: what it is asked, the building blocks the
decision covers, and proof of exactly which text it saw. The skill builds three files from
two the author keeps, and checks them afterwards.

| Kept by the author | Written by `build` |
|---|---|
| `index.md`: the brief, its front matter naming the pack | `<slug>-v<version>-decision-pack.pdf` |
| `bill-of-architecture.json`: the artefacts and their pinned files | `<slug>-v<version>-snapshot.zip` and `<slug>-v<version>.sha256` |

The format, digests and checks are in [references/pack-format.md](references/pack-format.md).

## Commands

Run from anywhere in the workspace; the root is the folder holding `.agents/skill-bindings.toml`.

```bash
python <skills>/decision-pack/scripts/decision_pack.py list
python <skills>/decision-pack/scripts/decision_pack.py build DP-ABB-001 [DP-SBB-002 ...]   # or --all
python <skills>/decision-pack/scripts/decision_pack.py verify DP-ABB-001 [...] [--record-only]
python <skills>/decision-pack/scripts/decision_pack.py doctor
```

| Command | What it does |
|---|---|
| `list` | Every pack found: id, version, folder, artefact count, whether built, and which pack it pins |
| `build` | Refreshes the bill (each artefact's state from its own front matter, digests, endorsements from the brief, the companion pin), then writes the zip, the PDF and the checksums. Packs that pin each other build companion first |
| `verify` | Checks the record (checksums, root digest, zip against bill, the bill embedded in the PDF, companion pin) and, unless `--record-only`, that no pinned file or brief has changed since. Exit 1 on any problem |
| `doctor` | The resolved bindings, the Python packages, the browser and the theme |

## Rules

1. **Record only what happened.** Endorsements live in the brief's `governance.endorsements`
   and are copied into the bill on each build. Never write one that has not been given.
2. **The bill follows the documents.** `build` takes each artefact's version, status and stage
   from its own front matter. To change what the pack says about a block, change the block.
3. **Rebuild rather than patch.** After a block or the brief changes, `verify` says so; rebuild
   the pack. After a forum has decided, issue a numbered addendum instead of overwriting.
4. **Read the PDF before it goes out.** Check the cover's contents and page ranges, that every
   diagram printed, and that no section breaks mid-thought. Then run `verify`.
5. **Keep organisation out of the skill.** Brand, classification, standard and names belong
   in the workspace's bindings and theme (below).

## Bindings

Everything is optional, in `[suite.decision-pack]` of `.agents/skill-bindings.toml`; paths
are relative to that file. [inputs.toml](inputs.toml) describes each option.

```toml
[suite.decision-pack]
roots          = ".."
theme          = "deck-theme.css"      # unset: [suite.markdown-deck] theme
styles         = "decision-pack.css"   # pack-only tokens: --pack-band, --pack-muted
organisation   = "Example Org"
classification = "INTERNAL"
standard       = "Decision Pack Standard v1.0"
standardDoc    = "../governance/standards/decision-packs.md"
catalogueName  = "the architecture catalogue"
timezone       = "Pacific/Auckland"
names          = "node ../scripts/identifier-names.cjs"   # prints {"ABB-001": "Example Block"}
```

The stylesheet names no colour. Every colour is a deck-theme custom property, so a pack
matches the repository's decks and one-pagers: `--heading`, `--on-heading`, `--accent`,
`--accent-deep`, `--accent-wash`, `--rule`, `--row-alt`, `--slide-fg`, `--code-inline-bg`,
`--font-body` and `--font-mono`, with the pack's own `--pack-band` and `--pack-muted`.

## Relation to composition

`composition pack --archive` prints a pack straight from a composition lock that the
composition skill walks and pins. This skill builds the forum's record from a brief and a bill
the author keeps, with focal blocks in full, summary cards, page stamps and companion pins.
Use composition to find and pin what an artefact is built from; use this skill for the record
that goes to the forum.
