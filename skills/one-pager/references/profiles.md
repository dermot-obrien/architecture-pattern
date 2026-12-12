# Profiles and the `one_pager` front matter block

What a one-pager shows is decided in two places: the **profiles** say what each kind of
document contributes, and a document's own **`one_pager` block** narrows that for one page.
Neither holds prose. A profile names sections, columns and front matter keys; the block names
which of the document's own points and panels to keep.

## The `one_pager` block

Optional, in the document's front matter. Every key is optional.

```yaml
one_pager:
  points: [1, 2, 3, 5]        # which Summary bullets, by position (default: the first five)
  overview_sentences: 3       # how many sentences of the Summary's first paragraph (default 3)
  hide: [Ports, Related]      # panel titles or foot groups to leave off
  diagram: components.svg     # another exported view to centre on (default: the model's view)
  tagline: "..."              # only to replace a missing deck:cover subtitle; prefer adding the tag
  kind: abb                   # only when detection picks the wrong kind
  panels:                     # replaces the kind's panels for this page (same shape as below)
    - { title: Ports, section: [Ports], columns: [{ header: Port }, { header: Name }], max: 6 }
```

`tagline` is the one key that carries words. Use it only when the document has no
`deck:cover` subtitle and adding one is not wanted; it is shown as the subtitle and nothing else.

Adding the block is a front matter change to the document: update `last_modified`, and leave
`status` and `provenance` alone.

## Profiles

`assets/profiles.json` holds the defaults. A repository binds `profiles = "<file>"` in
`[suite.one-pager]`; its `kinds` are merged over the defaults by name, and its other keys replace
them.

```json
{
  "overviewSentences": 3,
  "points": 5,
  "kinds": {
    "abb": {
      "label": "Architecture Building Block", "badge": "ABB", "colour": "#4A90D9",
      "match": { "frontmatter": { "building_block.type": "ABB" }, "id": "^ABB-\\d{3}" },
      "panels": [ ... ], "related": ["realised_by"]
    }
  },
  "chips": [ ... ],
  "skipSections": ["Revisions", "References"]
}
```

| Key | Meaning |
|---|---|
| `match.frontmatter` | Dotted front matter keys and the values that make a document this kind; tried first, in order |
| `match.id` | A regular expression on the identifier, tried when no kind matched on front matter |
| `labels` | Per series label, such as `{ "RA": "Reference Architecture", "SA": "Solution Architecture" }` |
| `panels` | At most three read well. A **table panel** has `section` (names tried in order; a leading section number is ignored), `columns` and `max`. A **headings panel** has `section` and `headings: 3` (the level). A **front matter panel** has `frontmatter`, `fields` and `headers` |
| `columns[]` | `header` (names tried in order, or a column index), `until` (a delimiter, or several: the cell is cut at the earliest), `words` (at most this many words, with an ellipsis), `label` (the column's heading on the page) |
| `stats` | Optional count tiles, none by default: `label`, `section`, and `count: "headings"` for sub-headings instead of table rows |
| `related` | Front matter keys whose identifiers go in the Related group |
| `chips` | The foot groups, for every kind: `section` and `column` (that table's ids), or `pattern` (every match in the document outside `skipSections`); `class: "risk"` draws them as risks |
| `meta` | Extra header facts, after Status: each has `label`, `frontmatter` (a dotted path), an optional `format` (`{value}` is replaced) and an optional `default` used when the field is absent. |

A long table of short cells (more than seven rows, at most two columns) is laid out as two
tables side by side; `layout: "single"` on the panel keeps it as one, `layout: "columns"` forces
two.

## Fitting

Every box is fitted in the browser before the page is printed: its type is shrunk to no less
than 72% of its size, then trailing rows, points or chips are dropped and replaced by
`+N more in the document`. `build` reports both. A page that needs either is carrying too much;
narrow it with the block above rather than accept it.
