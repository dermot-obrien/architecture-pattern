---
sidebar_label: Composition map
status: Draft
version: "0.1"
last_modified: 2026-11-27
author: "Dermot O'Brien"
provenance:
  origin: ai-generated
  review_state: ai-raw
---

# The composition map

A JSON file the workspace keeps, bound as `map = "<path>"` in `[suite.composition]` of
`.agents/skill-bindings.toml`. Paths inside it are relative to the workspace root.

```json
{
  "namespace": "AI",
  "roots": ["capabilities", "building-blocks"],
  "exclude": ["^building-blocks/abbs/[^/]+/ABB-[0-9]{3}/"],
  "lock_file": "composition.lock.json",
  "readiness": {"status": "Final", "review_state": "sme-validated"},
  "kinds": {
    "capability-area": {
      "label": "Capability areas", "id": "CA-[0-9]{2}", "forum": "TAF", "documents": ["canvas.md"],
      "edges": [
        {"rel": "comprises", "referenced_by": {"kind": "capability", "frontmatter": "capability.parent"}},
        {"rel": "flows-through", "table": {"document": "canvas.md", "section": "Flows", "column": "Pattern or gap"}}
      ]
    },
    "domain": {
      "id": "BC-[0-9]{3}", "id_fields": ["context_id"],
      "edges": [
        {"rel": "contains", "frontmatter": "contains"},
        {"rel": "consumes", "frontmatter": "consumes", "expand": false}
      ]
    },
    "abb": {"id": "ABB-[0-9]{3}"}
  }
}
```

| Key | Meaning |
|---|---|
| `namespace` | This catalogue's namespace code. `AI:ABB-024` is this catalogue's ABB-024; any other prefix is another catalogue's, pinned as `external` |
| `roots` | Folders searched for artefacts. An artefact is a folder holding `index.md`, `index.mdx`, `README.mdx` or `README.md` |
| `exclude` | Regular expressions over a folder's path (with a trailing `/`); matching folders and everything under them are skipped |
| `lock_file` | The lock's file name, written in the artefact's folder |
| `readiness` | The status and AI review state every part this catalogue owns must have before sign-off |
| `kinds` | Kinds of artefact, top level first. A bill of architecture lists parts in this order |

## A kind

| Key | Meaning |
|---|---|
| `id` | A regular expression for its identifiers. A folder whose name starts with one (then `-` or nothing) is that artefact |
| `id_fields` | Front matter fields holding the id, for artefacts whose folder is not named by it (a domain's `context_id`) |
| `documents` | Further documents in the folder pinned with the index (a capability area's `canvas.md`) |
| `forum` | The forum that approves it, used when the artefact's `approval.authority` does not say |
| `label` | The heading its parts take in a bill |
| `edges` | How its parts are found; each names a `rel` and one source below |

## An edge's source

Each source yields identifiers; a value or cell is read for the identifier it starts with, once
Markdown links, emphasis and code ticks are stripped, so `[ABB-035](/x)` and `AP-012 S1` both work.

| Source | Reads |
|---|---|
| `"frontmatter": "contains"` | A front matter field (dotted for nested); a list, or a string separated by `\|`, `;` or `,` |
| `"table": {"section", "column", "document"?, "optional"?}` | One column of every table in a section (and its subsections). `section` is a name or a list of names, matched without leading numbering ("4  ABB Realisation" is "ABB Realisation"). `column` is a header (alternatives with `\|`) or a zero-based index. `document` is a file in the artefact's folder, default its index. A missing section is a warning unless `optional` |
| `"referenced_by": {"kind", "frontmatter"}` | Every artefact of `kind` whose front matter field names this one: a capability's parent, a domain's `realises_capabilities` |
| `"registry": {"file", "column", "match"?, "contains"?}` | Rows of a CSV whose `match` columns equal, or whose `contains` columns list, `{id}` or `{folder}`; `column` holds the part's id |

`"expand": false` pins a part by its own documents only: the artefact relies on it through its
interface and does not sign off what it is built from. `"kinds": [...]` keeps only parts of
those kinds.
