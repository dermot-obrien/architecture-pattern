---
document_type: standards
title: "Domain Standard"
version: "0.1"
status: Draft
provenance:
  origin: ai-generated
  review_state: ai-raw
triggers:
  - "Defining the technology structure of a capability area or capability"
  - "Deciding which domain a building block belongs to"
  - "Replacing hand-drawn C4 diagrams with views generated from a model"
---

# Domain Standard

A **domain** is the technology view of one capability: the building blocks that take part in
delivering it, how they interact, its boundary and the ports at that boundary. It is a model in
the sense of the pattern standard, so everything that standard requires of a model holds; this
standard adds alignment, containment, ports and composition.

## 1. Alignment

1. A domain realises **exactly one** capability, and a capability has at most one domain.
2. A domain's identifier is derived from the capability's: `DOM-{capability}` by default
   (`DOM-CA-04`, `DOM-CP-121`). It is never numbered independently, so it cannot drift.
3. A domain's parent is the domain of its capability's parent. The domain tree mirrors the
   capability tree to whatever depth the capability tree has.
4. A capability area's domain is the **top-level domain**; a capability's domain is a child
   domain. Domains below that follow the capability tree if it goes deeper.
5. A domain is **implicit** until a capability needs an authored document, and is then derived
   from the registers alone. A domain is authored when it has something only an author can
   say: boundary, ports, connections, scenarios, controls.

What belongs where:

| On the capability | On the domain |
|---|---|
| What the enterprise must be able to do; organisation, people, process; maturity, horizon, definition stage; outcomes | Which building blocks deliver it and how they interact; boundary; ports; scenarios; controls on the technology; views |

A domain links to its capability and never restates it.

## 2. Containment

1. A building block is **owned** by exactly one domain: the domain of the one capability that
   realises it as **Primary**. A block realised Primary by two capabilities is an error to be
   resolved in the capabilities, not in the domain.
2. A block realised as **Supporting** is **consumed**: the domain depends on it, and it is
   reached through a port of the domain that owns it.
3. A block that realises an owned block (an SBB realising an ABB) is owned with it.
4. Ownership is read from the capabilities' realisation tables, which are authoritative. A
   building-block catalogue's own area column is checked against it (`abb_area_drift`), not
   trusted over it.
5. Actors and external systems are authored on the domain (`Kind` `actor`, `external`); owned
   and consumed blocks are never authored on it.

## 3. Ports

1. A **provided port** is an interface a domain offers its neighbours: an identifier local to
   the domain (`P1`), a name, the **part** behind it (an owned building block), a protocol, a
   contract and its **consumers** (domain identifiers). Its full identifier is
   `{domain}/{key}`, such as `DOM-CP-081/P1`.
2. A port is authored on the domain that owns its part, normally a leaf domain.
3. A **required port** is never authored. It is derived from the provided ports of other
   domains that name the domain, or a domain inside it, as a consumer. The two sides of an
   interface therefore cannot disagree.
4. The DDD relationship (open host service, published language, customer-supplier,
   conformist, anti-corruption layer, partnership) is recorded on the provided port.

## 4. Composition

A domain composes in three ways.

**Structurally**, by containment. For a domain D with children C:

| Derived | Rule |
|---|---|
| owned(D) | owned directly by D's capability, together with owned(C) for every child |
| consumed(D) | consumed directly or by any child, less owned(D): a dependency satisfied inside D is not a dependency of D |
| connections(D) | those authored on D (only between children), together with every child's |
| provided(D) | ports authored on D, together with each child's provided ports that have a consumer outside D (a UML delegation connector) |
| required(D) | ports authored on a domain outside D with a consumer inside D |
| contains(D) | D's child domains |
| consumes(D) | the domains owning consumed(D), and those providing required(D) |

A connection a parent authors between two child domains must use a port the provider's child
provides.

**Behaviourally**, by scenario. A scenario step may run a child domain's scenario or a
pattern's, through the `Uses` column, exactly as a composite pattern does: the call activity of
BPMN, the collaboration use of UML.

**By realisation.** Patterns and reference architectures are applied inside a domain, or across
several, and listed under Patterns Applied. Hosting profiles are overlays on a domain, never
separate domains. A solution that composes several domains outside the capability tree, such as
a platform or a business solution, is a reference architecture whose boxes are domains.

## 5. Views and C4

C4 is the notation domains are drawn in, and its semantics are kept. Its diagrams are not
authored; each is a view generated from the domain model and tagged with its viewpoint.

| C4 element | Domain construct |
|---|---|
| Person | A building block of kind `actor` |
| Software system (in scope) | The domain under view |
| External software system | A neighbouring domain reached through a port, or a block of kind `external` |
| Container | A building block: an SBB or service is a physical container with its technology; an ABB a logical container, drawn dashed, until an SBB is selected |
| Component | Inside a building block, on that block's own page; not repeated on the domain |
| Relationship | A connection (consumer to provider). One crossing the domain's boundary is a port |
| System landscape | A parent domain, its child domains drawn as regions |
| Dynamic diagram | A scenario overlay and its walkthrough |
| Deployment diagram | The services and nodes realising the domain's SBBs, owned by the bounded contexts that realise it |

| View | Viewpoint attribute | Shows |
|---|---|---|
| Context | `C4 system context` | The domain as one box, its actors, its upstream and downstream domains, labelled with the ports between them |
| Structure | `C4 container` | Owned and consumed blocks, in child-domain columns, and the connections |
| Domains | `C4 system landscape` | One region per child domain, and per domain consumed from |
| Scenario layers | `C4 dynamic` | One per scenario |

## 6. Relationship to bounded contexts and platforms

- A **bounded context** is the solution-space boundary: the team, the ubiquitous language, the
  aggregates and events, the deployable services. It **realises one or more domains**, ideally
  one, and owns services, not building blocks.
- A **platform** owns and funds. A domain records neither ownership nor funding.

## 7. Self-verification checklist

1. [ ] The domain realises one capability, and its identifier and parent follow from it.
2. [ ] Owned and consumed blocks come from the capabilities' realisation tables; none is authored.
3. [ ] Every out-of-scope line names the domain that owns it.
4. [ ] Every provided port names an owned part and at least one consumer domain.
5. [ ] No required port is authored.
6. [ ] A parent's connections between children each use a port.
7. [ ] Views are generated, and `check` and `model validate` pass.
