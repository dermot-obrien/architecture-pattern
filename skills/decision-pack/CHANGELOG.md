# Changelog: decision-pack

## [0.1.0] - 2026-12-20

- First release. `build`, `verify`, `list` and `doctor` for auditable decision packs: an A4
  landscape PDF with a cover and contents, the brief, focal artefacts in full, supporting
  summary cards and a verification appendix, every page stamped, the bill and a manifest
  embedded; a deterministic source snapshot; a checksum file; companion pack pins.
- Style from a deck theme's custom properties, and the organisation's context (classification,
  standard, catalogue name, time zone, identifier names) from `[suite.decision-pack]`.
- Each pack's slug, subtitle, focal artefacts and basis files in its brief's front matter.
- `build` takes each artefact's version, status and stage from its own front matter, and the
  endorsements from the brief, so the bill cannot claim more than the documents say.
- Links to Markdown pages follow Docusaurus routing: `slug`, then `id`, then the path.
