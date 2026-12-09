# Paper workflow

Paper work begins only after explicit owner authorization. Research records are
the source of mathematical truth, writing review governs exposition, and Kicho
governs LaTeX project operations.

## Manuscript directories

Each manuscript is an independent Kicho project in a root-level `paperN/`
directory. Here `N` is a positive integer written without leading zeroes:
`paper1/`, `paper2/`, and so on.

- Assign the next unused number when the owner authorizes a new manuscript.
- Treat the number as a permanent creation-order identifier, not a priority or
  publication-order ranking.
- Never renumber manuscripts or reuse a number, including after withdrawal,
  archival, or removal.
- Register every manuscript in [`PAPERS.md`](../PAPERS.md), and update its
  working title and status there without changing its number.
- Keep each manuscript's TeX sources, bibliography, Kicho outputs, and
  `CLAIMS.md` inside its own `paperN/` directory.

The unnumbered `paper/` form and zero-padded forms such as `paper01/` are not
valid manuscript directories.

## Readiness pipeline

Use one agent for ordinary drafting, proof checks, style review, field checks,
and referee simulation. These are distinct tasks, not a requirement to spawn
reviewers. Use independent review only when the owner explicitly requests
delegation for that run. Freeze the reviewed version, preserve the reviewer's
provenance, and follow the installed writing skill's independent-review protocol
when available. Do not label a writer's own review as independent or reuse an
old independent verdict for a changed manuscript.

1. Identify the exact durable claims proposed for inclusion and verify their
   evidence status in the relevant thread records. Map each load-bearing
   theorem label in the relevant `paperN/CLAIMS.md`.
2. Read the [language-specific writer guidance](SKILLS.md), mandatory rules
   and local decisions. Draft or revise the TeX source without silently
   changing theorem scope.
3. Reopen the rules and start the [writer check](WRITING-COMPLIANCE.md).
   Review structure and prose using `WRITING-PHILOSOPHY.md`, the common author
   profile resolved by `STYLE.md`, and the paper's local overlay if present.
4. Check field-specific notation and conventions.
5. Audit every load-bearing proof under `PROOF-AUDIT.md`.
   For a `verified-formally` claim, also inspect its formal statement and
   alignment record under `FORMALIZATION.md`; do not substitute build success
   for manuscript-level mathematical review.
6. Simulate a skeptical referee reading of novelty, dependencies, and scope.
7. Run `kicho check` from the relevant `paperN/`.
8. Run `kicho build` and inspect the resulting PDF sufficiently to catch likely
   compilation, reference, and layout failures.
9. Recheck repairs and affected uses on the final inputs. Preserve the
   previous whole-paper record before replacing it with a verified one.
   Keep focused checks in temporary files. Separately, record proof and
   writing reviews against the reviewed inputs
   using [`REVIEW-RECORDS.md`](REVIEW-RECORDS.md). Each mapped claim must link to
   current passing proof and writing records. A shared record may cover several
   explicitly listed claims. Preserve the actual reviewer and review mode.
10. Run `uv run python tools/research_lint.py --strict` from repository root to
    confirm that mappings, writer checks, review records and owner-check provenance are
    current. The strict command checks all mapped papers, not only the current
    one; report unrelated migration debt separately and do not invent its
    missing checks to make the command pass.

Do not call the manuscript complete while any included load-bearing claim is
open, unverified, or supported only beyond its recorded scope.
Ordinary checkpoints may proceed with reported migration warnings. Completion
of a particular paper requires all of its mapped claims and review inputs to
pass the applicable strict checks. A hash match is input identity, not proof
correctness or evidence that a reviewer actually performed the review.

## Kicho operations

Use Kicho for the operation it names:

```text
init -> write -> check -> build -> review -> split/flatten -> archive -> submit
```

- `doctor` checks the local Kicho and LaTeX environment.
- `check` validates the project without compiling.
- `build` compiles the document.
- `clean` removes generated LaTeX files.
- `split` and `flatten` transform source organization.
- `archive` creates a project snapshot.
- `submit` prepares a local submission package.

Inspect transformed and submission outputs before relying on them. If an
ordinary operation cannot be completed with Kicho, inspect the command help and
report the obstruction before using an ad hoc workaround.

## Review separation

| Gate | Decides | Does not decide |
|---|---|---|
| Research records | claim status, scope, provenance | prose quality or TeX health |
| Proof audit | mathematical completeness of an argument | authorial style |
| Formal verification | kernel/trust checks and formal-to-informal alignment | owner-checking or prose quality |
| Writing reviews | structure, clarity, field fit, author style | evidence status |
| Kicho | reproducible project and submission operations | correctness or exposition |

Any failure returns to the responsible layer. A successful Kicho build does
not certify a theorem, and a proof audit does not certify the generated PDF.
