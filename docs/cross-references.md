<!-- SPDX-License-Identifier: CC-BY-4.0 -->

# Cross-references

An identifier such as `ABB-024` is unique only inside the catalogue that minted it. When one platform's patterns use another platform's building blocks, a reference has to say whose block it means. The `cross-reference` skill gives every catalogue a short code and writes references as `code:ID`:

| Written as | Means |
|---|---|
| `ABB-024` | ABB-024 in this catalogue |
| `ops:ABB-024` | ABB-024 in the catalogue whose code is `ops` |

When a site is built, both forms of reference, in text or as a Markdown link target, become links into the owning catalogue. The full rules are in [the skill's specification](../skills/cross-reference/references/specification.md).

## What it needs

Node 18 or newer. No other skills, no npm packages, and no particular site generator: the registers, the CLI and the check work anywhere, and the Docusaurus plugins are optional.

Install it like the other skills (see the [README](../README.md#install)), for example:

```bash
gh skill install dermot-obrien/architecture-pattern cross-reference
```

## Binding it

```toml
[suite.cross-reference]
namespaces    = "../registers/identifier-namespaces.csv"   # required
external      = "../registers/external-identifiers.csv"
schemes       = "../registers/identifier-schemes.csv"      # a CSV with a prefix column
localManifest = "../registers/local-ids.json"              # or localRegister, or localMap
proxies       = ["../registers/abb-proxies.csv"]            # optional: local proxies of foreign blocks
proxyLinks    = "authoritative"                            # default; "proxy" links to proxy pages
scan          = ["../docs"]                                 # default: the whole workspace
```

Paths are relative to the bindings file, as for the other skills.

`localManifest`, `localRegister` or `localMap` tells the skill which identifiers your own catalogue publishes and where. `localRegister` is the [register](configuration.md#register) the pattern skill numbers patterns from, so one CSV both hands out `AP-007` and makes it a link. A built site's `id/index.json` is a valid manifest. A module given as `localMap` exports a function returning a Map or an object of identifier to page.

Then run the post-install check from the workspace root:

```bash
node .agents/skills/cross-reference/scripts/check.cjs
```

## The two registers

The namespace register has one row per catalogue, with your own marked `self = yes`. A catalogue with a published site needs only its row: its identifiers resolve to `{base_url}id/{id}/`, or to its `url_template`. A catalogue whose identifiers don't look like `ABB-024` says what they look like in `id_pattern`, a regular expression, so each catalogue keeps its own identifier scheme and nothing about it is assumed.

The identifier register has one row per foreign identifier whose page can't be built from its code, such as a building block kept as a page in a wiki or a file in another repository. Its `url` wins over the namespace's template.

A code is 2 to 6 lower case letters or digits, starting with a letter, unique, and never one of your identifier prefixes. The register owner agrees each code, because every catalogue uses the same ones.

## Commands

```bash
node .agents/skills/cross-reference/scripts/xref.cjs validate
node .agents/skills/cross-reference/scripts/xref.cjs list
node .agents/skills/cross-reference/scripts/xref.cjs resolve ops:ABB-024
node .agents/skills/cross-reference/scripts/xref.cjs check --offline
```

`check` ignores fenced and inline code, so examples in documentation are never checked. Without `--offline`, it checks other catalogues' references against their manifests; an unreachable site is reported, not failed.

## Docusaurus

`remark-xref.cjs` turns references into links, with the block's name as a tooltip. `id-routes.cjs` writes `id/<ID>/` redirects for every identifier you publish, and the `id/index.json` manifest. Both take your catalogue's identifier map as an option; the wiring is in [SKILL.md](../skills/cross-reference/SKILL.md#docusaurus). `fromRegister('registers/catalogue.csv')` builds both options from the register. With `bare: true`, `remark-xref` also links an identifier written without a code, `AP-004`, when the register knows it, so a mention in any page becomes a link to the published pattern. With `linkInlineCode: true`, an inline code span holding exactly one identifier or reference, `` `AP-004` `` or `` `ext:ABB-024` ``, becomes a link too; a code span with anything else in it is left alone. With `schemeRoutes: true`, `id-routes` also writes `<scheme>/<ID>/`, such as `abb/ABB-024/`, and the manifest gives `scheme_template`.

`cache-key.cjs` keeps Docusaurus's persistent build cache honest. Links are written into a page as it compiles, and Docusaurus reuses a compiled page until its own text, the site config or Docusaurus itself changes, so a page could keep old links after a register changed: a catalogue publishing its `base_url`, a proxy set to redirect, an identifier moving. Given the same register paths and local map as the other two, it folds a digest of them into the cache version, so a change to any of them rebuilds every page.

A namespace's `url_template` may use `{base_url}`, `{id}`, `{id_lower}`, `{scheme}` (the prefix, lower case), `{scheme_upper}`, `{area}` and `{area_lower}` (a segment between prefix and number, as in `ABB-EII-001`), so a catalogue that files its pages by kind or area needs no per-identifier rows.

### Proxies

A catalogue may keep a local proxy for a block another catalogue owns, for instance to hold the ports its own designs assume until the owner publishes them. `proxies` names one proxy register, or a list of them such as one per kind: columns `local_id`, `authoritative_ref` and `redirect_on_publish`, with optional `local_name`, `local_path`, `federation_role`, `authoritative_name`, `owning_domain`, `owning_architect` and `rationale`. A proxy page records what this catalogue assumes of the block, such as the ports its designs expect; no link goes to it. `remark-xref` links a proxy's identifier, bare or in your own namespace, to the owner's page whenever the owner has a URL for it, and leaves it as plain text until then. `redirect_on_publish` decides the routes: once it is `true` and the owner publishes, `id-routes` sends `/id/{local_id}/` straight to the owner's page and the manifest lists it under `redirects`. Pass the same `proxies` option to both plugins. To link to proxy pages as before, set `proxyLinks = "proxy"` in the bindings, or the `proxyLinks` option of `remark-xref`. Section 8 of the [specification](../skills/cross-reference/references/specification.md) has the rules.

## Worked example

[skills/cross-reference/examples/catalogue](../skills/cross-reference/examples/catalogue/README.md) has three catalogues: one with its own site, one with a published site, and one with no site whose identifiers are registered one by one.
