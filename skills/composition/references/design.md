---
sidebar_label: Composition design
status: Draft
version: "0.1"
last_modified: 2026-11-27
author: "Dermot O'Brien"
provenance:
  origin: ai-generated
  review_state: ai-raw
---

# Composable sign-off: design

## 1. The problem

A reference architecture (RA) is tabled with a decision pack: the RA, then each building block
in its Building Blocks table, with a `manifest.json` inside the PDF recording each item's id,
front matter `version`, status and review state, and the repository commit
(`tools/scripts/build-decision-pack.mjs`). That is the right idea, but as a pin it has four gaps
that stop it from composing upward to capabilities and capability areas:

| Gap | Consequence |
|---|---|
| The pin lives only inside a generated PDF; nothing is committed | The repository cannot say what was approved, and cannot check it later |
| Items are pinned by their hand-kept `version` | Almost every artefact is `"0.1"`; content changes without the version moving, so a version pins nothing |
| One level deep | An RA's participating pattern is printed, but nothing pins what that pattern is built from in turn; an area pinning an RA cannot rely on the RA's sign-off |
| Hard-wired to patterns | Capabilities, capability areas and domains have their parts in different places (front matter, canvas tables, registers), and none can be packed |

## 2. The design in one paragraph

Every artefact that can be signed off gets a **composition lock**, `composition.lock.json`,
committed beside it. The lock lists every part reachable from the artefact, at every level, each
pinned by the **git blob id** of each of its documents (content-addressed, so recoverable exactly
with `git cat-file -p`) and by a **digest** over its blobs and its parts' digests: a Merkle tree
over the composition graph. A part that is **already approved and has its own lock** is a
boundary: it is pinned by that lock's root digest and not walked again. That is what makes
sign-off compose: an area pins its RAs' sign-offs, an RA pins its patterns' and ABBs'. The
decision record cites the root digest; `check` says, at any later time, whether and how the
repository has drifted from it.

## 3. Levels and edges

The composition graph for this repository, as bound in `governance/metamodel/composition-map.json`:

| Artefact | Composed of | Read from |
|---|---|---|
| Capability area (CA) | Its capabilities | Each capability's `capability.parent` |
| | Its flows' patterns and RAs | Canvas `## Flows`, `Pattern or gap` column |
| | Its RAs | Canvas `## Reference architectures` (optional; see section 7) |
| | Its lane's ABBs | Canvas `## Target-state diagram`, `Element` column |
| Capability (CP) | ABBs that realise it | `## ABB Realisation`, `ABB` column |
| | Domains that realise it | Each domain's `realises_capabilities` |
| Domain (BC) | ABBs it contains | Front matter `contains` |
| | ABBs it consumes (pinned by content only) | Front matter `consumes`, `expand: false` |
| RA and pattern (AP) | Patterns it applies | `## Patterns Applied`, first column |
| | Patterns its scenarios run | `## Scenarios`, `Uses` column |
| | Its building blocks | `## Building Blocks` / `## Required Building Blocks`, first column |
| ABB, SBB | (leaves) | |

The graph is a DAG, not a tree: ABB-050 is reached from CP-081, from BC-014 and from BC-027,
and is pinned once. Each edge keeps its relation (`comprises`, `realised-by`, `contains`,
`consumes`, `composes`, `runs`, `applies`), so the bill can say why each part is there.

## 4. What a pin is

```json
"ABB-050": {
  "kind": "abb", "title": "ABB-050 LLM Gateway", "version": "0.1",
  "status": "Draft", "review_state": "ai-raw", "mode": "expanded",
  "documents": [{"path": "building-blocks/abbs/.../index.md", "blob": "5f1c..."}],
  "content": "sha256(content, id, blobs...)",
  "digest":  "sha256(node, id, content, rel:id:digest of each pin...)"
}
```

| Pinned as | When | Digest |
|---|---|---|
| `expanded` | A part this sign-off covers | Its content and every pin's digest |
| `reference` | Reached only by `expand: false` (consumed through an interface) | Its content only |
| `boundary` | Approved and carrying its own lock | Its lock's root digest; not walked |
| `external` | Another catalogue's id (`OPS:ABB-123`) | Its id |
| `unresolved` | Named with no page | A readiness issue |

`version` is kept for people; the blob and digest are the pin. Two locks with the same root
digest pin exactly the same documents. A digest moves when anything beneath it moves, so the
diff can say which part changed and whether it changed **without a version change**, which is
the audit finding the current manifest cannot make.

## 5. Readiness

The same rule as the pattern decision pack, generalised: every part this catalogue owns is
`Final` and, where AI was involved, `sme-validated`; the root has an `approval` block naming its
forum; boundary parts are approved already; external parts are decided in their own catalogue.
The verdict is `not-ready`, `ready`, `endorsed` or `approved`, from the root's
`governance.stage`. Nothing in the skill sets a stage.

## 6. Lifecycle

| Step | Who | Tool |
|---|---|---|
| See the composition and what blocks sign-off | Author | `npm run composition -- tree CA-06` |
| Freeze: write and commit the lock with the sources | Author | `npm run composition -- lock CA-06 --write` |
| Endorse, citing root digest and commit | Enterprise architect | `governance.endorsements` (unchanged) |
| Approve, attaching the bill or decision pack | TAF | `approval.decision_pack`, plus `approval.composition_digest` (proposed) |
| Detect drift | CI | `npm run check:composition`, failing when an approved lock has drifted |
| Re-sign-off or return to Draft | Owner | Governance progression standard, unchanged |

A lock written over uncommitted sources records them in `uncommitted` and warns.

## 7. What the CA-06 exemplar shows

`capabilities/CA-06-ai-ops/composition.lock.json` is the first lock (not ready for sign-off; it
is a baseline, not an approval). It pins 74 parts: 13 capabilities, 8 domains, 3 patterns and
50 ABBs, 10 of them by reference only. Findings worth acting on:

1. **RA-023 Model Access is not in CA-06's composition**, although it is the reference
   architecture for CP-081 LLM Gateway Management and attributes cost to CA-06. No RA declares
   the capabilities it realises, and the canvas names only patterns. Either add a
   `## Reference architectures` table to the canvas (the map already reads it), or add
   `realises_capabilities` to RA front matter and a `referenced_by` edge on capabilities. The
   second is the better long-term choice: the RA author states it once.
2. **Flows F4 and F5 are gaps**, so the area's sign-off is of a partial design by construction;
   the lock records that faithfully rather than hiding it.
3. **151 readiness issues**, nearly all Draft / ai-raw. Sign-off of an area is gated by its
   weakest leaf; the bill gives the punch list, kind by kind.
4. **RA-023 and SBB-019 use `review_state: curated_ai`** (underscore), not `curated-ai`;
   readiness flags it as not validated, which is correct, but the value is invalid under the
   front matter standard.

## 8. Where the work sits

| Piece | Where | Why there |
|---|---|---|
| Graph, digests, lock, diff, readiness, bill | `.skills/composition` (skill) | Generic: any repository with a map can use it; developed here, moved upstream later (`.skills/README.md`) |
| What this repository's artefacts are and how they link | `governance/metamodel/composition-map.json`, bound in `.agents/skill-bindings.toml` | Repository-specific, so never inside the skill |
| Printing a PDF from the built site | `tools/scripts/build-decision-pack.mjs` (repository) | Needs this site's build and print styles |

## 9. Next increments

1. **Decision packs read the lock.** Done for capability areas and capabilities:
   `npm run decision-pack -- CA-06` (or `CP-085`) runs the skill's `pack`, which prints from
   the Markdown with no site build, so one pack can be built while other sessions build the
   site. Still to do: move RA and pattern packs onto `compose()` as well, so their manifests
   gain blobs and digests (the RA manifest today drops the fingerprint it computes), and print
   them without a site build too.
2. **Front matter for the approval.** Propose `approval.composition_digest` and
   `approval.composition_commit` in the governance progression standard (a human decision).
3. **CI.** Add `check:composition` to `check:model` once one lock is approved.
4. **RA capability declarations** (finding 1), then re-lock CA-06.
5. **Site.** Render the bill on the area's page, with each part linked, via the existing
   remark auto-link plugin.
6. **Move upstream** to `architecture-pattern` as `skills/composition`, tagged
   `composition--v0.1.0`.
