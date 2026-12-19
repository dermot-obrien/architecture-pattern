# Decision packs

The `decision-pack` skill builds the record an architecture forum decides on, and checks it
afterwards. It is for the moment a set of building blocks goes to a forum: the brief says what
is asked, the bill says which blocks and which of their files, and the pack proves exactly
which text the forum saw.

## What you keep, and what it writes

In a pack folder you keep `index.md`, the brief, and `bill-of-architecture.json`, the bill.
`build` writes, beside them:

- `<slug>-v<version>-decision-pack.pdf`, A4 landscape:
  - a cover with the endorsements, the digests and contents with page ranges;
  - Part I, the brief;
  - Part II, each focal block in full with its diagrams, then a summary card for each
    supporting block;
  - Part III, a verification appendix listing every pinned file's SHA-256 and how to check it
    with no git.

  Every page is stamped with the pack, its readiness, the classification and the root and
  snapshot digests. The bill and a manifest of sections and pages are attached to the PDF.
- `<slug>-v<version>-snapshot.zip`: every pinned file, the brief, the bill, the basis files
  and `VERIFY.txt`, in sorted order with a fixed date.
- `<slug>-v<version>.sha256`: the PDF's and the zip's checksums, for the forum's minutes.

The format of the brief's front matter and the bill, and how the digests are computed, are
in [the pack format](../skills/decision-pack/references/pack-format.md).

## A first pack

1. Make a folder beside the focal block, for example
   `building-blocks/abbs/ABB-001-example/decision-pack/`.
2. Write `index.md`:
   - front matter: `id: DP-ABB-001`, a `title`, a quoted `version` and a `pack` block with
     `focal: [ABB-001]`;
   - body: the brief, with what the forum is asked to decide.
3. Write `bill-of-architecture.json`:
   - `focal_artefact`, `forum` and `readiness_verdict`;
   - an `artefacts` list, with each block's `id`, `kind`, `name`, `dir` and the `files` to pin.
4. Run `python <skills>/decision-pack/scripts/decision_pack.py doctor`, then
   `build DP-ABB-001`.
5. Read the PDF: the contents, the page ranges, every diagram, and no section broken
   mid-thought. Then run `verify DP-ABB-001`.

## Your organisation's style and context

The skill names no organisation, colour or marking. Its stylesheet uses the custom properties
of a deck theme, the same file [markdown-deck](https://github.com/dermot-obrien/markdown-deck)
and the `one-pager` skill use, so a pack looks like the repository's decks. The rest is bound in
`[suite.decision-pack]` of `.agents/skill-bindings.toml`:

| Setting | For |
|---|---|
| `theme` | The deck theme. Unset, `[suite.markdown-deck] theme` |
| `styles` | Pack-only tokens: `--pack-band`, the gradient under banners, and `--pack-muted` |
| `organisation` | The cover and the PDF's metadata |
| `classification` | The marking stamped on every page |
| `standard`, `standardDoc` | The standard packs are kept to: named on every page, and its document frozen into every snapshot |
| `catalogueName`, `documentBase` | Where the pack's links point. Links to Markdown pages become published routes |
| `timezone` | The local freeze time |
| `names` | A command printing identifier names as JSON, so `ABB-001` reads "ABB-001 Example Block" at first mention |

[inputs.toml](../skills/decision-pack/inputs.toml) lists every setting.

## Keeping a pack true

- Endorsements are written once, in the brief's `governance.endorsements`, and only once
  given. Every build copies them into the bill.
- Each block's version, status and stage come from its own front matter at build time.
- `verify` fails when the record is damaged, and when a pinned block or the brief has changed
  since the pack was frozen. In either case, rebuild before the pack is tabled. After the
  forum has decided, table a numbered addendum instead of rebuilding.
- A pack that builds on another, for example a solution block's pack resting on its
  architecture block's pack, pins that pack's record in `dependency_version_pins`. Build both
  together and the companion goes first.
