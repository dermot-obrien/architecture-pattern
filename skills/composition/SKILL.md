---
name: composition
description: Pin what an architecture artefact is composed of, at any level, for sign-off and audit. Builds a composition lock for a capability area, capability, domain, reference architecture or pattern, naming every part beneath it (capabilities, domains, RAs, patterns, ABBs, SBBs), each pinned by the git blob of its documents and a Merkle digest of everything below it, with an approved part pinned by its own lock rather than walked again. Checks committed locks for drift, says what changed and whether it changed without a version change, and writes a bill of architecture for a decision record. Use when asked to sign off, freeze, lock, baseline or pin a capability area, capability, domain, RA or pattern; to see what a capability area is built from; to check whether what was approved has drifted; or to produce the dependency summary for a decision pack.
compatibility: Node 18+. Loads gray-matter and marked from the workspace through createRequire (npm install gray-matter marked). csv-parse the same way when a composition map reads CSV. This skill ships no node_modules of its own.
metadata:
  version: "0.2.0"
  status: "Draft"
  provenance: "origin: ai-generated; review_state: ai-raw"
---

# Composition

An artefact is signed off with the versions of what it is built from. This skill works out
what that is, from the documents themselves, and fixes it in a lock committed beside the
artefact: `composition.lock.json`. The lock is what a decision record cites, and what an
auditor checks against the repository later.

The skill is generic. Which artefacts exist, how each is identified and which of its fields,
tables or registers name its parts is the workspace's **composition map**, bound as
`map = "<path>"` in `[suite.composition]` of `.agents/skill-bindings.toml`. The map's format is
in [references/composition-map.md](references/composition-map.md); why the lock is shaped as it
is, in [references/design.md](references/design.md).

## Commands

Run from the workspace root; `node <skill>/scripts/composition.mjs <command>`.

| Command | What it does |
|---|---|
| `doctor` | Reads the map, counts the artefacts of each kind under its roots, lists duplicate pages and committed locks |
| `tree <ID>` | The composition level by level: each part's version, status, AI review state and digest. `--json` gives the lock it would write |
| `lock <ID> --write` | Writes `<artefact folder>/composition.lock.json`. Without `--write`, prints it |
| `check [<ID>...]` | Every committed lock (or those named) against the repository now: what was added, removed, changed (and whether without a version change), restated or repinned. Exits 1 when an approved lock has drifted, or any has with `--strict` |
| `bill <ID> [--out <file>]` | A Markdown bill of architecture: every part grouped by kind, pinned blob and digest, readiness issues, how to audit |
| `pack <ID> [--out <dir>] [--file <name>] [--link-base <url>] [--archive]` | A decision pack PDF printed from the Markdown on A4 landscape pages, with no site build: contents and readiness (including primary and secondary endorsements from `governance.endorsements`), the artefact, each part of a kind marked `"pack": "full"`, the bill, then a summary of every other part. The lock and a manifest are embedded. Diagrams print from their exported SVGs; one not yet exported is named in its place. With `--archive`, also writes a deterministic, git-independent `<stem>-snapshot.zip` (all pinned source documents, `composition.lock.json`, and `VERIFY.txt`) and a `<stem>.sha256` checksum sidecar. Post-approval condition closures or co-endorsements use [assets/addendum-template.md](assets/addendum-template.md) rather than overwriting an approved pack |

## How parts are pinned

| Pinned as | When | Pinned by |
|---|---|---|
| `expanded` | A part this sign-off covers | Its documents' git blobs and, through its pins, every part beneath it |
| `reference` | Named only through an edge with `"expand": false`, such as a domain's `consumes` | Its own documents' blobs; its parts are its own business |
| `boundary` | Approved, with a `composition.lock.json` of its own | That lock's root digest; it is not walked again, so sign-offs compose |
| `external` | Another catalogue's identifier (`OPS:ABB-123`) | Its identifier; it is decided there |
| `unresolved` | Named, but no page was found | Nothing: a readiness issue |

A digest changes when anything beneath it changes, so a capability area's digest moves when one
ABB that one of its domains contains is edited. Two locks with the same root digest pin exactly
the same documents.

## Signing off

1. `tree <ID>` and resolve the readiness issues: every part `Final` and, where AI was involved,
   `sme-validated`; the artefact's `approval` block names its forum. Parts already approved with
   their own lock need nothing.
2. Commit the sources, then `lock <ID> --write` and commit the lock. A lock written over
   uncommitted sources says so.
3. Cite the lock's root digest and commit in the decision record, and attach the bill
   (`bill <ID>`) or the decision pack built from it.
4. `check` in CI. An approved artefact whose lock has drifted is either re-signed off or
   returned to Draft (the governance progression standard).

Never edit a lock by hand, and never set an artefact's governance stage: the lock records what
the documents say; only enterprise architects endorse and only forums approve.
