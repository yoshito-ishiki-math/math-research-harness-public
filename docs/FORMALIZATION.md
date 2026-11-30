# Lean formalization and verification

Lean is used here both as a proof-development environment and as a source of
formal evidence. This workflow follows the proven pattern used in the local
Gromov--Hausdorff-space research harness while remaining project-neutral.

## What an owner request authorizes

An ordinary request such as “prove this in Lean”, “formalize this theorem”, or
“Leanで証明して” authorizes repository work needed for the exact stated
theorem. The agent should create the Lean and Lake files, pin the environment,
run the checks, and report the result rather than merely returning a code
snippet.

The request does not by itself authorize formalizing nearby results, changing a
paper, starting a broad formalization program, creating a public repository, or
submitting the result to an external registry.

## Evidence boundary

Keep these questions separate:

1. Does the Lean project compile?
2. Does the production theorem pass the Lean kernel with the recorded trust
   boundary and without placeholders?
3. Does the formal statement express the exact informal mathematical claim,
   with the intended hypotheses, conventions, quantifiers, and conclusion?

A build answers only the first question. The status `verified-formally`
requires both the kernel/trust gate and the informal-alignment gate. It does not
mean `proved/owner-checked`; only the owner assigns that status.

A bounded `#eval`, search, test battery, or decision-procedure run is normally
`verified-computationally`. It becomes formal theorem evidence only when a
theorem declaration passes the full gates below.

## Locations and reproducibility

Durable projects belong at:

```text
formalizations/<thread>/<project>/
```

Disposable Lean experiments belong at:

```text
.research-scratch/<thread>/<session>/
```

Each durable project must record or commit:

- `lean-toolchain` with an exact Lean release;
- `lakefile.toml` or `lakefile.lean`;
- `lake-manifest.json` when Lake dependencies are used;
- the production `.lean` files;
- dependency revisions and relevant package versions; and
- `formalization.yaml`, mapping advertised declarations to source files,
  placeholder counts, and compiler-visible axioms; and
- exact build and replay commands.

Do not rely on whichever global Lean version happens to be active. Project-local
`.lake/` build state is ignored by Git and must be reproducible from the pinned
files.

### Prepare dependencies without duplicating mathlib

Use the harness bootstrap before a direct `lake update`:

```bash
uv run python tools/lean_bootstrap.py \
  --project formalizations/<thread>/<project>
```

The command derives a cache key from the exact Lean toolchain, platform, and
complete set of pinned Git dependencies in `lake-manifest.json`. If another
project has already registered the same environment, it restores an independent
`.lake/packages` tree from that snapshot. On macOS and supported Linux file
systems the restoration uses copy-on-write data, so unchanged mathlib sources
and build artifacts share physical storage without making the projects share a
writable directory.

For the first project using a new dependency graph, fetch the revisions in its
existing manifest and register the resulting snapshot. Lake resolves new pins
when creating a manifest for the first time.

```bash
uv run python tools/lean_bootstrap.py \
  --project formalizations/<thread>/<project> \
  --fetch
```

If a previous download left an incomplete `.lake/packages`, inspect it first,
then use `--replace-incomplete`. The tool moves the old directory to a timestamped
`.lake/packages.incomplete-*` backup before restoring or fetching anything.

Set `MATH_RESEARCH_HARNESS_LEAN_CACHE_DIR` or pass `--cache-dir` to choose a
shared writable cache location. The default is the normal per-user cache
directory. Keep the same cache location across harness repositories to obtain
cross-repository reuse. The snapshot is disposable derived state. It never
replaces `lean-toolchain`, the Lake configuration, `lake-manifest.json`, or the
recorded replay commands, and it must not be committed.

Do not replace `.lake/packages` with a direct symlink to a writable shared
checkout. A bare `lake clean` deletes build directories for every package in a
workspace and would therefore interfere with other projects. The bootstrap's
copy-on-write clone retains isolation while saving the unchanged physical
blocks.

## Record present Lean progress

For an active durable project, create its project-local `PROGRESS.md` with:

```bash
uv run python tools/lean_progress.py \
  --project formalizations/<thread>/<project> \
  --write \
  --target <thread>:<claim-id>
```

The human sections record the exact current target, what is already established
in Lean, the first obstruction, the next action, and any informal-alignment
risk. Rewrite these sections as the position changes. Do not append a session
diary; Git preserves earlier states.

The automated block inventories Lean sources, declarations, real
`sorry`/`admit` placeholders, pinned dependencies, advertised results, and the
project Git state. Refresh it after a coherent change. To run and record an
actual build at the same time, use:

```bash
uv run python tools/lean_progress.py \
  --project formalizations/<thread>/<project> \
  --write \
  --build
```

The complete build output is kept locally under `.lake/progress/last-build.log`.
Omit `--write` for a report-only scan. A recorded build failure can be useful
handoff information, but neither `PROGRESS.md` nor a successful build is proof
evidence. Once the production theorem passes the full verification and
alignment gates, move the durable result into `formalization.yaml` and the
formal verification note. Remove the progress record when there is no active
work state; Git retains it as history.

## Statement review and production proof

When the translation itself is nontrivial, separate statement review from the
production theorem:

- a challenge or statement-review file may isolate definitions and the target;
- it may temporarily contain `sorry`, but must not be imported by the
  production build graph;
- the production solution file must contain the theorem that will be cited;
- the advertised theorem and its imported production graph must be free of
  `sorry`, `admit`, unfinished goals, and equivalent placeholders.

Record the exact theorem name and file path. Avoid silently strengthening,
weakening, or changing the statement merely because another formulation is
easier to formalize.

## Kernel and trust audit

For the production theorem:

1. run the project build, normally `lake build`;
2. replay the relevant file directly, normally
   `lake env lean <path-to-file.lean>`;
3. inspect the source and production import graph for placeholders;
4. record `#print axioms <fully.qualified.theorem>` or an equivalent
   compiler-visible axiom audit;
5. identify any classical axioms, quotient principles, external generated
   code, native computation, or other trust assumptions that matter; and
6. preserve the commands and outputs needed for another agent to repeat the
   check.

An empty or expected axiom report is evidence about the named declaration, not
about the intended informal meaning.

## Informal alignment audit

Compare the formal and informal statements line by line. Record at least:

- the meaning of every main formal object;
- all hypotheses and their scope;
- quantifier order and implicit parameters;
- equality, equivalence, isometry, quotient, completion, or coercion choices;
- finite versus unrestricted scope;
- the exact conclusion; and
- any direction of implication that is not formalized.

The audit must end with exactly one of:

```text
Verdict: pass
Verdict: fail
Verdict: pending
```

Use `pass` only when the exact canonical claim matches. If the code builds but
alignment is unresolved, keep the evidence status `unverified` and use work
state `formal-statement-needs-review`. If the proof is incomplete, use
`formalization-in-progress`.

## Durable verification record

Use [`templates/FORMALIZATION-SUMMARY.md`](../templates/FORMALIZATION-SUMMARY.md)
for the note linked from a `verified-formally` claim. The record must retain the
following exact headings so the repository lint can check its shape:

- `## Formal statement`
- `## Informal alignment`
- `## Verification`
- `## Trust boundary`
- `## Reproduction`

The alignment section must contain an exact `Verdict: pass` line. This lint gate
also requires the record's `Formal project` link and `Theorem` field to resolve
to the same declaration in that project's `formalization.yaml`. It checks that
the manifest's source file exists, contains the named declaration, records
`sorry_count: 0`, lists compiler-visible axioms, and belongs to a project with
a pinned `lean-toolchain` and Lake file. Ordinary lint checks declaration names
and namespaces in the source. Strict lint elaborates each advertised source
with the project's Lean environment and matches the full name against that
file's compiler-generated declaration index. Prepare its dependencies first.
The mathematical alignment and axiom audit still require their recorded checks.

Start the project manifest from
[`templates/FORMALIZATION.yaml`](../templates/FORMALIZATION.yaml). Keep
`status.main_results` limited to declarations that the project actually
advertises. Add `comparator_config` only when that file exists and has really
been checked. The template follows the portable `formalization.yaml` shape,
but an external registry may require a newer schema or additional disclosure;
validate against that registry's current schema at publication time.

At a canonical checkpoint, commit the pinned Lean project, verification record,
and affected claim/ledger state together. Report compilation, kernel/trust
verification, and informal alignment separately in owner-facing communication.
