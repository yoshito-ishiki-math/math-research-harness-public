# Writing philosophy

Mathematical writing should expose an argument's structure and relative
importance, not merely serialize facts. Correctness is necessary but is
reviewed separately under `PROOF-AUDIT.md`.

## Principles

- Give each section and paragraph a clear mathematical role.
- State the central idea before technical detail when doing so improves
  orientation.
- Introduce notation shortly before its first substantive use.
- Distinguish motivation, statement, proof, consequence, and limitation.
- Let emphasis follow mathematical importance; not every observation deserves
  theorem-level weight.
- Prefer direct mathematical prose to generic academic filler.
- Use transitions only when they express an actual logical relationship.
- Repeat hypotheses when needed to prevent ambiguity, not mechanically.
- Make the architecture of a proof visible without turning it into a list of
  routine deductions.
- State limitations where readers might otherwise infer a stronger result.

For the practical checks on quantifier order, dependent constructions,
representatives, decisive formulas, and hypothesis boundaries, use the
completion checks in [`PROOF-AUDIT.md`](PROOF-AUDIT.md) and the active profile
resolved by [`STYLE.md`](STYLE.md). A writing review reports the exact location
and missing explanation. It does not treat formula counts or prohibited-string
matches as mathematical certification.

## AI-generated prose checks

Review substantial drafts for:

- repeated openers such as “Note that” or “In this paper”;
- mechanical “First / Next / Finally” sequences;
- uniform paragraph length or sentence rhythm;
- unsupported adjectives such as “obvious”, “natural”, or “important”;
- definitions introduced long before they matter;
- generic background that delays the paper-specific problem;
- paragraphs that list facts without explaining their argumentative role;
- repeated conclusions or hypotheses that add no precision; and
- polished language concealing an unresolved mathematical dependency.

These are diagnostic signals, not forbidden strings. Revise for mathematical
function rather than optimizing a word-count rule.

## Review boundary

A writing review may recommend restructuring, shortening, terminology changes,
or additional orientation. It must not silently repair a mathematical gap,
change claim status, or alter the theorem's scope. Send those issues to the
proof audit and canonical research records.
