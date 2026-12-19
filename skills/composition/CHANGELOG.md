<!-- SPDX-License-Identifier: CC-BY-4.0 -->

# Changelog

## [0.2.0] - 2026-12-19

### Added

- `pack --archive` also writes `<stem>-snapshot.zip`, a deterministic, git-independent archive of every pinned source document with `composition.lock.json` and a `VERIFY.txt` recipe, and a `<stem>.sha256` sidecar for the PDF and the archive, so a pack can be verified after the repository is gone.
- The pack's contents page lists the primary and secondary endorsements from `governance.endorsements`, and the readiness record carries them.
- `assets/addendum-template.md`, an append-only addendum for closing conditions or recording a co-endorsement after approval, anchored to the parent pack's digests.

## [0.1.0]

- First release.
