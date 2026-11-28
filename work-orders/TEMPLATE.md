---
id: WO-000
swarm: backend            # backend | frontend
status: open              # open | in-progress | blocked | done
design: docs/design/<feature>.md
depends_on: []            # other WO ids, if any
---

# WO-000: <short title>

## Goal
One or two sentences: what this order delivers and why.

## In scope
- Files or folders the builder may change

## Out of scope
- What not to touch

## API contract
Endpoints, request and response shapes, or component props shared with the other swarm. Copy this section word for word into the matching order on the other swarm.

## Acceptance criteria
- [ ] Checkable statement
- [ ] Checkable statement

## Test plan
- Happy path:
- Error paths:

## Security notes
Inputs to validate, auth rules, data that must not be logged.

## Follow-ups
(Filled in by the coordinator from security WARN findings.)
