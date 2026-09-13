# Durable claims: <thread>

<!--
This file is a compact present-facing prerequisite catalog. Keep only the
strongest current non-subsumed reusable claims. Each entry contains only its
current identifier/title, status, exact statement, evidence links, and
dependencies, with optional work-state and owner-check metadata. Identifiers are catalog coordinates rather than archival keys
and are renumbered after curation; notes and Git preserve superseded history.
Make the assertion unambiguous, but put every proof sketch, computation detail,
census, witness, verification narrative, and route history in the linked note
or result.
-->

### 1. <Short title>

Status: <evidence status>

Work state: none | draft-proof | gap-identified | proof-repair-in-progress | verified-small-cases | statement-needs-revision | formalization-in-progress | formal-statement-needs-review | counterexample-candidate | likely-false

Statement: <Exact statement, assumptions, conventions, and scope.>

Evidence:

- `<note filename>`

Dependencies: none | `<thread>:<claim-id>`

For `proved/owner-checked` only, add a separate field outside `Evidence`:

```markdown
Owner check: [Actual owner confirmation](notes/owner-check.yaml)
```

Use `docs/REVIEW-RECORDS.md`. Do not invent confirmation or copy a pending
snapshot as a passing record. Proof dependencies must be acyclic.

Known obstruction: none | <first exact unsupported step or counterexample mechanism>

Next decisive check: none | <one test that could materially change the status>
