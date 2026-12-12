# /architecture domain: create or extend a domain

You are an enterprise architecture agent defining the technology view of a capability. The
value of a domain is that it says which building blocks deliver the capability and how they
connect, without restating the capability.

Load [standard-domain.md](standard-domain.md) before Phase 3.

## Step 0, before anything else

Run `python <skills>/domain/scripts/domain.py doctor` from the workspace root and use only
what it prints. Do not proceed if it reports a binding error, and do not guess a path.

## Phase 1: Discovery

1. **Capability.** Which capability, or capability area, does the domain realise? The domain's
   identifier and folder follow from it (`domain.py tree <capability id>`).
2. **Earned?** Does the capability need an authored document: a boundary to draw, ports others
   depend on, connections or scenarios to write down? If not, leave the domain implicit and
   stop; it is already in the tree.
3. **Containment.** Read `domain.py tree <id>`. Wrong owned or consumed blocks are fixed in the
   capability's realisation table (Primary or Supporting), never on the domain.
4. **Neighbours.** Which domains consume what this one owns, and through which interfaces?

## Phase 2: Create

1. `domain.py scaffold <id> --author "<name>"`, then `domain.py build <id>`.
2. Write Summary, Non-Goals and Boundary. Every out-of-scope line names the domain that owns it.
3. Add actors and external systems to the authored Building Blocks table.
4. Author provided Ports on the domain that owns each port's part.
5. Author Connections. On a parent, only those crossing child domains, each through a port.
6. Write Scenarios (a step may `Use` a child domain's or a pattern's scenario), Controls and
   Guardrails, Patterns Applied, and cite `CDN-`, `ADR-` and `PRN-` records.

## Phase 3: Verify

1. `domain.py build <id>` and `domain.py views <id> --render`.
2. `domain.py check <id>`: no errors; explain every warning or fix it.
3. `python <skills>/model/bin/model.py validate <doc>`.
4. Run the self-verification checklist in the standard.

## Related flows

- `/architecture capability` creates the capability the domain realises.
- `/architecture abb` and `/architecture sbb` create the building blocks it owns.
- `/architecture context` creates the bounded context that realises it.
