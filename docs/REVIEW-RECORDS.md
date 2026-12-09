# Review records and migration

Review records bind a human or agent verdict to specific inputs. They do not
prove the mathematics, authorize a new review, or change any evidence status.
Ordinary `research_lint.py` reports missing, pending, or stale records as
warnings and exits successfully if no errors exist. `--strict` promotes these
warnings to errors. Dependency cycles and existing record inconsistencies
remain errors in both modes. JSON output includes each issue's `severity` and
uses overall status `ok`, `warning`, or `error`.

Do not backfill an old review with today's inputs as if those inputs had been
checked. Recover the actual confirmation and version or perform an authorized
new check. During migration, retain the recorded evidence status, report the
missing provenance, and use the warning to track the debt. A paper cannot be
called ready while its required records are missing or stale. An owner-check
warning cannot be closed by an agent's own confirmation.

The [writer’s rule-by-rule record](WRITING-COMPLIANCE.md) covers one
manuscript. It cannot replace any claim-level record below or grant a proof,
owner or independent review verdict.

## Create a pending snapshot

From the repository root, print a snapshot for the exact authorized scope:

```bash
uv run python tools/review_snapshot.py --kind proof --paper paper1 \
  --claim sample-inquiry:1
```

Use `--kind writing` for an exposition review. Repeat `--claim` when the same
review explicitly covers several claims. Use `--kind owner` for the evidence
supporting `proved/owner-checked`; this kind need not specify a paper. The tool
prints YAML to stdout and never writes a record or assigns a passing verdict.
Store the output as an ordinary scoped record, for example in a paper's
`reviews/` directory or the owning thread's `notes/` directory.

The output has `version: 1`, `kind`, pending `verdict`, unset `date`, unset
`reviewer`, unset `provenance`, `mode`, and claim fingerprints in `claims`.
Paper snapshots also contain `paper` and a `files` mapping. Complete the fields
only after the actual check:

- `date`: the real confirmation or review date in `YYYY-MM-DD` form;
- `reviewer`: the actual owner or reviewing agent, preserving its provenance;
- `mode`: `owner`, `single-context`, or explicitly authorized `independent`,
  as appropriate for the record kind;
- `verdict`: `pass` only after the corresponding check passes;
- `provenance`: a local report/confirmation file relative to the YAML record,
  optionally with a fragment locator, or an HTTP(S) URL to the actual source.
  The snapshot itself is not confirmation evidence.

Preserve an exact quotation or locator for an owner's confirmation in its
source note. Do not infer owner-checking from an edit request, a build, an
agent review, or permission to implement a tool. For an authorized status
upgrade, fingerprint the resulting canonical claim status while retaining the
actual statement and evidence the owner checked; do not manufacture a changed
statement under the old approval.

YAML shape, path existence, and fingerprints can be checked automatically.
Truthfulness of the recorded confirmation and report requires source review.
The lint does not fetch URLs or decide whether a report justifies its verdict.

## Link the records

In an owner-checked canonical claim, add a separate field, outside `Evidence`:

```markdown
Owner check: [Owner confirmation](notes/owner-check.yaml)
```

In each `paperN/CLAIMS.md` mapping, add:

```markdown
Proof review: [Proof audit](reviews/proof.yaml)

Writing review: [Writing review](reviews/writing.yaml)
```

Keep ordinary mathematical proof/source links under `Evidence`. Do not place
snapshot files there, since that would create a fingerprint self-reference.
A proof and writing review have separate verdicts even when the same agent
performs them. A record may serve several mappings only when its `claims`
mapping contains every covered canonical claim and the report explicitly checks
the corresponding manuscript statements and labels. The lint does not parse
TeX theorem semantics or establish agreement of the mathematical statements.

## What changes invalidate a snapshot

Claim fingerprints include the parsed exact statement, evidence status,
declared dependency graph, and bytes of directly linked local evidence files
for the claim and all transitive dependencies. The statement runs to the next
record field and includes its displayed formulas, lists and subsequent
paragraphs. A numbered heading such as `### 1. Result` has identifier `1`.
Recheck the scope of older reviews whose fingerprints omitted part of a
statement or whose keys included the numbering period. Work-state and review-link
changes are excluded. The traversal terminates on a cycle, but lint rejects
cycles, including self-dependency and cross-thread cycles, with a displayed
path. Hypothetical research routes belong in work notes rather than cyclic
proof dependencies.

Paper fingerprints conservatively cover all `.tex`, `.bib`, `.sty`, `.cls`,
`.bst`, `.bbx`, `.cbx`, `.def`, `.ltx`, and `.latexmkrc` inputs within the selected
paper directory, excluding generated/cache directories and the paper's
Kicho `archives/` and `submission/` copies. Added and removed
sources count as changes. This intentionally may require reconfirmation after
a harmless source edit; it does not diagnose a mathematical defect. Keep
archived sources outside the active paper source tree when they should not
participate in a review.

This is not a recursive TeX or Markdown dependency resolver. Include additional
repository files that affect the result with repeatable
`--extra-file path/from/repository/root`, for example external inputs, figures,
the local style overlay, or proof certificates referenced inside a note.
Resolve the actual input set during review. Record the path and version of any
external author profile in the writing report and re-review when applicable
rules change; external files and remote-source updates are not automatically
monitored. Directory symlinks within the active source tree are rejected rather
than silently omitted. Review input paths must resolve inside the repository.

After a substantive change, perform the required renewed review and replace or
supersede the affected snapshot with an accurately dated report. Do not merely
refresh hashes on a record with `verdict: pass`. Preserve earlier versions in
Git or the existing correction-note workflow. The tools never rewrite status,
approval, or review records.

## Readiness

```bash
uv run python tools/research_lint.py
uv run python tools/research_lint.py --strict
```

The first command is the ordinary checkpoint check. The second is the paper
readiness gate and checks all papers and owner-checked claims. It follows
literal TeX inputs from each paper's `main.tex`, checks that each theorem-like
result has a mapped label, and locates every mapped label in an active
statement. It reports unresolved inputs for inspection. For documents that
generate environments or labels through macros, check the compiled manuscript
and use literal labels for the claim map. In addition to
normal mapping checks, mapped load-bearing claims need an adequate evidence
status and current passing proof and writing records. Report unrelated papers'
migration debt separately; do not silently repair or certify their mathematics.
Preserve fictional fixtures as fictional and never invent real owner approvals
to satisfy a test or example.
