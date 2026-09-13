# Proof audit

Use this audit before labeling an argument complete, placing it in a paper, or
making it a load-bearing dependency. Apply effort in proportion to the claim's
consequence and risk; routine consequences need less ceremony than a theorem
that closes a campaign.

## Completion gate

A proof may be called complete only when all applicable checks pass:

- every object and nonstandard term is defined before use;
- every quantified variable has a declared domain;
- variables are bound before the formulas that use them, with the order of
  dependent quantifiers explicit;
- interdependent existential objects form one statement with their allowed
  dependencies visible, even when the proof constructs them in stages;
- the conclusion exactly matches the stated theorem, including scope;
- cases are exhaustive, including empty, degenerate, and boundary cases;
- each imported theorem has an identified source and matching hypotheses,
  conventions, and scope;
- no `open`, `unverified`, `disputed`, or merely computational claim is used as
  a proved lemma;
- finite verification is not promoted to a universal argument;
- existence, uniqueness, well-definedness, and choice claims are justified
  where they occur;
- uses of compactness, finiteness, genericity, rigidity, or regularity are
  explicit;
- arguments for convergence, continuity, boundedness, compactness, separation,
  or approximation expose the decisive identity or estimate when one is needed;
- equivalence classes and their concrete representatives are distinguished,
  with different names for representatives serving different roles; pointwise
  formulas follow the choices, and any required independence of those choices
  is justified;
- derived vectors, functions, measures, and maps have separate definitions and
  an explicit relationship;
- a changed ambient space, metric, or correspondence has its induced object or
  formula specified instead of relying on `the same formula` or `same relation`;
- an infimum is called a minimum or least value only after attainment is proved
  under the active hypotheses;
- notation is consistent with the surrounding argument; and
- the proof establishes the announced result without silently strengthening or
  weakening the hypotheses.

Identify exactly which conclusion requires an additional hypothesis using an
explicit conditional clause or separate statement. Separate formulas with
different logical roles so that each later inference has an exact reference.
A chain proving a single bound need not be split mechanically. Missing formulas
are diagnostic targets, not automatic proof failures. Distinguish a valid but
compressed argument needing exposition from an inference with no justification.

## Audit procedure

1. Rewrite the exact theorem as quantifiers, domains, hypotheses, and
   conclusion.
2. List its load-bearing dependencies and their evidence status.
3. Locate the first step that is not definition expansion, a cited result, or a
   justified deduction.
4. Test minimal and degenerate examples selected for the argument's vulnerable
   mechanism.
5. Check local-to-global transitions, changes of convention, and implicit
   identifications separately.
6. Record the first unsupported step before attempting a repair.
7. Re-run the audit after any repair that changes the statement or proof
   architecture.

## Verdicts

- `pass`: the exact stated proof passes the applicable completion checks;
- `pass with editorial changes`: the proof is mathematically complete but its
  presentation needs revision;
- `gap identified`: an exact unsupported step is known;
- `dependency unresolved`: completion depends on a claim lacking adequate
  evidence;
- `statement needs revision`: the argument proves a different scope or
  conclusion; or
- `refuted`: a checked counterexample invalidates the statement.

An audit verdict does not by itself assign `proved/owner-checked`; only the
owner can do that. Preserve a substantial audit as a durable note when it
changes canonical state or prevents repeated reliance on a broken argument.

For a paper readiness check, bind the verdict to the exact reviewed claim,
dependency evidence, and manuscript inputs using
[`REVIEW-RECORDS.md`](REVIEW-RECORDS.md). Changed inputs require renewed review;
never regenerate a passing snapshot merely to silence the warning. Report
single-context and explicitly authorized independent reviews distinctly.

For Lean evidence, this informal proof audit does not replace the formal
workflow. Apply the kernel/trust and statement-alignment gates in
[`FORMALIZATION.md`](FORMALIZATION.md) before using `verified-formally`.
