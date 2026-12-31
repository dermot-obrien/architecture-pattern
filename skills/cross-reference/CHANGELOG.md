<!-- SPDX-License-Identifier: CC-BY-4.0 -->

# Changelog

## [0.8.0] - 2026-12-31

### Added

- Shared registry sync (`scripts/lib/sync.cjs`, `xref.cjs sync [--check] [--source <dir|url>] [--self <ns>]`) and `registrySource` binding in `inputs.toml`: syncs local `identifier-namespaces.csv` (and optionally `external-identifiers.csv`) from a central folder or `https://` URL while preserving this catalogue's own `self = yes` row and excluding `self` rows from `external-identifiers.csv`. `--check` exits 1 on drift for CI.
- Declarative front matter identifier discovery (`scripts/lib/discover.cjs`: `fromFrontmatter`, `combineLocal`, `parseFrontMatter`) and `localFrontmatter` binding: lets any catalogue resolve local identifiers (and `former_ids`/`aliases`) directly from Markdown YAML front matter without writing per-repository glue, and combine multiple local sources (`localRegister` + `localFrontmatter`).
- Alias folders and bare-scheme index redirects in `id-routes.cjs` (`aliases: [{scheme, folder}]` and `indexes: [{folder, target}]`).
- CLI helpers `xref.cjs dump [--json]` and `xref.cjs manifest --out <file> [--base-url <url>]` for inspecting local maps and generating a static `id/index.json` pre-build.

### Fixed

- `scripts/check.cjs` now handles list-valued `proxies` bindings and recognises `localFrontmatter` alongside `localManifest`, `localRegister` and `localMap`.

## [0.7.0] - 2026-12-20

### Added

- `id_pattern` in the namespace register: a regular expression for what a catalogue's identifiers look like, so each catalogue keeps its own identifier scheme. References in text, link targets and inline code are recognised by their catalogue's own pattern, and the identifier and proxy registers are checked against it. An empty `id_pattern` keeps the default, a prefix, a dash and more. A pattern that is not a valid regular expression skips its row with a warning.
- `findReferences(text, registers, {bare})` in `lib/registers.cjs`: every reference in a text, each matched by its catalogue's pattern. `remark-xref` and `xref check` use it; `referenceRegex` stays for older callers and assumes the default pattern.

## [0.6.0] - 2026-12-20

### Changed

- No link lands on a proxy page. A reference to a local proxy's identifier, bare or in the catalogue's own namespace, links to the block the proxy stands in for whenever that block has a URL, whatever `redirect_on_publish` says, and stays plain text until then. A proxy page records what the catalogue assumes of the block; `redirect_on_publish` now decides only the identifier's routes. `proxyLinks = "proxy"`, in the bindings or as a `remark-xref` option, keeps the earlier rule.

### Added

- `proxyTarget(localId)` on the loaded registers: where a link to a proxy's identifier goes.

## [0.5.0] - 2026-12-19

### Added

- `scripts/docusaurus/cache-key.cjs`, a Docusaurus plugin that folds a digest of the registers and the local map into the persistent build cache's version. Docusaurus reused a compiled page until its own text or the site config changed, so a page could keep links resolved against old registers after a catalogue published its `base_url`, a proxy was set to redirect or a page moved.

### Changed

- The tests' proxy and `url_template` fixtures use a neutral `ext:` catalogue and generic identifier areas.

## [0.4.0] - 2026-12-19

### Added

- Proxy registers. `proxies` in `[suite.cross-reference]`, and the `proxies` option of both Docusaurus plugins, name one register or a list of them of local blocks that stand in for a block another catalogue owns. A proxy with `redirect_on_publish` set resolves to the owner's page once the owner publishes; until then, and when it is not set, to the local page. The manifest lists redirected identifiers under `redirects`, and `validate` counts the proxies.
- `url_template` placeholders `{id_lower}`, `{scheme}`, `{scheme_upper}`, `{area}` and `{area_lower}`, for catalogues that file pages by kind or area.
- `linkInlineCode` in `remark-xref`: an inline code span holding exactly one identifier or reference becomes a link.
- `schemeRoutes` in `id-routes`: also writes `<scheme>/<ID>/` redirects, and `scheme_template` in the manifest.

## [0.3.1] - 2026-10-17

### Changed

- The example catalogue, the specification's example and the tests use the `AP` series, the architecture pattern's, in place of the retired `PAT`.

## [0.3.0] - 2026-10-15

### Added

- `localRegister`, a binding: this catalogue's identifiers from the register CSV the pattern skill numbers from, an `id` column and a `url` or `path` column. Set it, `localManifest` or `localMap`.
- `scripts/lib/local-register.cjs`: `fromRegister(file)` returns the `localUrlFor` for `remark-xref`, linking to each identifier's Markdown file relative to the page with `<id> <name>` as the tooltip, and the `localMap` for `id-routes`, following the docs plugin's routes. A row's `url` wins.
- `remark-xref` option `bare`: also link an identifier written without a code, such as `PAT-004`, when the catalogue knows it. Never inside a heading, never from a page to itself, and an unknown one is left alone without a warning.

## [0.2.0] - 2026-10-03

### Added

- `remark-xref`: `localUrlFor(id, file)` is given the page being built, and may return `{url, title}`, so a catalogue can link its own identifiers to Markdown files relative to the page, which Docusaurus resolves and checks, with the target's title as the tooltip.
- `id-routes`: `localMap` is called with `{routes}`, each doc's source file mapped to its permalink, collected in `allContentLoaded`, so redirects can follow the docs plugin's own routes. A permalink that starts with the site's `baseUrl` is accepted.

## [0.1.1] - 2026-10-03

### Fixed

- Paths in `[suite.cross-reference]` are relative to the bindings file, as every other skill's are, not to the workspace root. A workspace binding `namespaces = "registers/..."` must now say `"../registers/..."`. Command-line flags stay relative to the working directory.

## [0.1.0] - 2026-10-03

### Added

- The `cross-reference` skill: references to another catalogue's identifiers as `code:ID` compact URIs, with a bare identifier always meaning this catalogue.
- The namespace register (short codes of 2 to 6 characters, unique, never an identifier prefix) and the identifier register (one foreign identifier and its exact URL), both validated on load with a reason for every skipped row.
- `scripts/xref.cjs`: `validate`, `list`, `resolve` and `check`, which ignores fenced and inline code and checks other catalogues against their manifests.
- `scripts/check.cjs`, the post-install check, and `inputs.toml`, the `[suite.cross-reference]` bindings.
- Docusaurus plugins: `remark-xref.cjs`, which turns references into links with a tooltip, and `id-routes.cjs`, which publishes `id/<ID>/` redirects and the `id/index.json` manifest. Both take the catalogue's own identifier map as an option.
- `references/specification.md` and a worked example of three catalogues.
