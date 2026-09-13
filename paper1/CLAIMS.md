# Paper claim map

This file maps theorem-like statements in the manuscript to their primary
durable research claims. It is a traceability layer, not a second claim catalog.
The canonical statement, proof, status, and provenance remain in the owning
thread.

Add an entry whenever a numbered theorem, proposition, lemma, or other
load-bearing statement enters the manuscript. Use the TeX `\label` as the
stable heading identifier.

```markdown
### <tex-label> — Main theorem

Canonical claim: <thread>:<claim-id>

Evidence status: proved/owner-checked

Last checked: 2026-08-01

Proof review: [Proof audit](reviews/proof.yaml)

Writing review: [Writing review](reviews/writing.yaml)
```

`tools/research_lint.py` verifies that the canonical claim exists, that the
recorded evidence status is current, and that `Last checked` has ISO date form.
It also checks that linked proof and writing records match the claim, its
dependency evidence, and the active manuscript sources. Missing or stale review
records are warnings by default and errors with `--strict`. See
[`review records`](../docs/REVIEW-RECORDS.md). The links inside the example are
placeholders, not completed reviews. No manuscript claims are mapped in the
placeholder paper.
