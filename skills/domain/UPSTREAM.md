# Where this skill lands upstream

This skill was built locally in `.skills/domain/` so that it could be developed while other
work changed the installed skills under `.agents/skills/`. Nothing in `.agents/skills/` was
modified. To upstream, diff this folder and move each part to its home:

| Here | Upstream repository | Upstream home | Notes |
|---|---|---|---|
| `scripts/domain.py`, `scripts/domainlib/` | architecture-pattern | `skills/domain/` as a new skill, or `skills/pattern/scripts/domain.py` | Imports the `model` package; no change to `model` is required |
| `assets/templates/domain.md` | architecture-pattern | `skills/pattern/assets/templates/domain.md`, as `builtin:domain` | Then bind `[suite.pattern.types.domain]` (`template = "builtin:domain"`) |
| `references/standard-domain.md` | architecture-continuum | `standards/domains/standard-domain.md`, vendored into `skills/architecture/references/standards/domains/` | Amend `standard-bounded-context.md`: a context realises domains and owns services, not ABBs |
| C4 mapping (standard section 5) | architecture-continuum | A "How C4 maps onto domains" section in `standard-c4-context-diagram.md` | |
| `references/flow-domain.md` | architecture-continuum | `skills/architecture/references/flows/domain.md`, plus a row in its SKILL.md flow table and `domainDir` in `inputs.toml` | `/architecture domain` |
| `references/domain.schema.json` | architecture-continuum | `standards/schemas/v1.1.x/domain.schema.json`, composing `envelope.schema.json`; add `domain` to `ArtefactKind` | |
| `ontology/domain.schema.json` | architecture-continuum | Merge `Domain` and `DomainPort` into `ontology/architecture.schema.json` | Bound here as an extra `[suite.ontology]` module meanwhile |
| `checks.py` rules needing only the model | diagram-model | Optionally `validate.py` (ports, view semantics) once domains are stable | Not needed for correctness |
| Graph mapping | delivery-planning | `knowledge-graph`: Domain and DomainPort nodes; `realises`, `contains`, `owns`, `consumes`, `provides`, `requires` edges | Repo-side: `governance/metamodel/knowledge-graph-map.json` |

Run the tests before and after moving: `python -m unittest discover -s .skills/domain/tests`.

## Not yet done

- **Domain scenarios that `Uses` another domain's scenario.** The model skill finds participating patterns under `patternsRoot` and the patterns register only, and matches ids with `pattern_id` (`[A-Z]{2,5}-[0-9]{3}`). Supporting `DOM-CP-061 S1` in a `Uses` cell needs two things in diagram-model: a `pattern_id` that admits domain ids, and a lookup that also reads the domain register. Domains compose structurally (contains, rollup, ports) today.
- **Retiring the bounded-context pages' C4 sections.** That means `gen-domains.py`'s `context_*`, `container_view`, `component_view` and `composite_view`, and the `c4-system-context.*` files. Each BC is to name the domains it realises (`realised_by_contexts` on the domain is the other end). The work waits for the in-flight edits to those pages.
- **The composition skill's map** (`governance/metamodel/composition-map.json`) knows domains only as `BC-NNN`. Add kinds for `DOM-CA-NN` and `DOM-CP-NNN` that read the front matter `contains` and `consumes` this skill keeps.
- **Realisation overlays per hosting profile.** These are now partly retired by ADR-0029; re-key the survivors from BC to DOM if they are kept.
