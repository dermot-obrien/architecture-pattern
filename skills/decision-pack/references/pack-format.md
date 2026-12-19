# Decision pack format

A pack is a folder with two files the author keeps, and three the skill writes.

| File | Kept by | What it is |
|---|---|---|
| `index.md` | Author | The decision brief: what is asked of the forum, the motions, the bill in words, the challenge and the sign-off. Its front matter names the pack |
| `bill-of-architecture.json` | Author, refreshed by `build` | The artefacts the decision covers and the files of each that are pinned |
| `<slug>-v<version>-decision-pack.pdf` | `build` | The A4 landscape record |
| `<slug>-v<version>-snapshot.zip` | `build` | Every pinned source file and `VERIFY.txt`, deterministic |
| `<slug>-v<version>.sha256` | `build` | Checksums of the PDF and the zip |

## Front matter of `index.md`

```yaml
id: DP-ABB-001                 # matches [suite.decision-pack] idPattern
title: "Decision pack: ABB-001 Example Block"
version: "1.0"                 # quoted, so 1.10 stays 1.10
status: Draft
governance:
  stage: Ready                 # shown as the brief's status
  endorsements:                # copied into the bill on every build
    - role: "Primary architect"
      by: "A. Person"
      date: ""
      outcome: "Pending"
pack:
  slug: ABB-001-example-block  # file stem; unset, the id without DP-
  subtitle: "One line under the title on the cover"
  brief_title: "Decision brief" # Part I's name in the contents
  focal: [ABB-001]             # printed in full; unset, the bill's focal_artefact
  basis:                       # extra files frozen into the snapshot, from the workspace root
    - building-blocks/abbs/ABB-001-example-block/basis/options-analysis.md
```

Record an endorsement only once it has been given. The bill copies `governance.endorsements`
on every build, so the brief is the one place it is written.

## `bill-of-architecture.json`

```json
{
  "focal_artefact": "ABB-001",
  "forum": "Architecture Review Board",
  "readiness_verdict": "Ready for endorsement",
  "governance_constructs": [],
  "artefacts": [
    {
      "id": "ABB-001", "kind": "abb", "name": "Example Block",
      "role": "Focal block",
      "dir": "building-blocks/abbs/ABB-001-example-block",
      "files": ["index.md", "components.drawio"]
    }
  ]
}
```

- `files` lists what is pinned in each artefact's folder. After a build it is a map of file to
  a short digest, and `files_sha256` holds the full digests.
- `build` refreshes `version`, `status`, `governance_stage` and `review_state` of each artefact
  from that artefact's own front matter, so the bill cannot claim a state the document does not.
- `print: "full"` on an entry prints its whole document instead of the focal sections.
- `diagrams: [{"file": "construct.svg", "title": "Construct"}]` on an entry replaces the
  default diagrams printed after it.
- A pack that builds on another names it, and the blocks of it that it relies on:

  ```json
  "dependency_version_pins": {
    "companion_decision_pack": {"id": "DP-ABB-001"},
    "pinned_blocks": [{"id": "ABB-001"}]
  }
  ```

  `build` fills in the companion's version, root digest and PDF and zip checksums. Built
  together, the companion goes first. Built alone, the companion's existing record is pinned
  only if `verify` passes on it.

## Digests

- A file: SHA-256 of its bytes.
- An artefact: SHA-256 over `<file>\0<file sha256>\n` for each pinned file, in order.
- The root: SHA-256 over `<id>:<version>:<artefact sha256>\n` for each entry, governance
  constructs first, then artefacts.

The zip uses sorted entries and a fixed date, so the same sources give the same entries. Its
`VERIFY.txt` carries the freeze time, so each build's zip, and so its checksum, is new.

## `verify`

`verify` checks, for each pack:

1. The PDF and zip match the `.sha256` file.
2. The root digest matches the artefact digests, and every pinned file in the zip matches the bill.
3. The bill embedded in the PDF is the bill beside it.
4. A companion pin matches the companion's current record.
5. Unless `--record-only`: every pinned file and the brief are unchanged in the workspace.

A failure in 1 to 4 means the record itself is wrong. A failure in 5 means the catalogue has
moved on since the pack was frozen: rebuild the pack, or table an addendum, before relying on it.
