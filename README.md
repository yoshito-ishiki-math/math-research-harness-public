# Math Research Harness


This is a public derivative of [Haruhisa Enomoto's math-research-harness](https://github.com/haruhisa-enomoto/math-research-harness).
The original MIT license and attribution are retained. The added workflows are
portable extracts; personal research records, author profiles, source corpora,
and private development history are not included. See [PUBLIC-RELEASE.md](PUBLIC-RELEASE.md).

[日本語版 README](README.ja.md)

This repository is a starting point for owner-directed mathematical research
with AI agents. It organizes conversation, evidence, literature, computation,
scratch work, durable notes, canonical state, and Git checkpoints. Its sample
inquiry is fictional and uses placeholders such as `Property P`, `Condition A`,
and `setting S`.

**Version 0.4.0** flags possible metric compounds for contextual review and checks that [writing records](docs/WRITING-COMPLIANCE.md) explain their decisions. See [specialized audits](docs/SKILLS.md) for proofs, translations and citations.

**Version 0.3.1** rejects invalid arXiv source replacements and detects missing resource hashes and stale catalog entries.

**Version 0.3.0** adds [writer checks for English and Japanese manuscripts](docs/WRITING-COMPLIANCE.md).
After drafting, the writer reopens the applicable rules, inspects each candidate
and checks affected uses. The strict check detects missing, incomplete and stale
records. The unchanged fictional sample still works without installing skills.

## Start here

- Agents follow [`AGENTS.md`](AGENTS.md); Claude discovers the same contract
  through [`CLAUDE.md`](CLAUDE.md).
- Optional cross-thread mathematical conventions live in
  [`docs/PROJECT-FOUNDATIONS.md`](docs/PROJECT-FOUNDATIONS.md); mathematical
  work normally starts from `STEERING.md` and the relevant thread ledger.
- Owners can begin with [`docs/OWNER-GUIDE.md`](docs/OWNER-GUIDE.md).
  A Japanese translation is available at
  [`docs/OWNER-GUIDE.ja.md`](docs/OWNER-GUIDE.ja.md).
- The worked interaction is in
  [`examples/WORKED-SESSION.md`](examples/WORKED-SESSION.md).
- The generic literature workflow is in
  [`docs/LITERATURE.md`](docs/LITERATURE.md).
  It includes provenance-aware zbMATH metadata retrieval and optional
  MR-number-based MathSciNet BibTeX retrieval.
- Computational reproducibility is described in
  [`docs/COMPUTATIONS.md`](docs/COMPUTATIONS.md).
- Manuscript writing and independent exposition review run through the
  portable skills recorded in [`docs/SKILLS.md`](docs/SKILLS.md); this
  repository keeps only the local overlays in
  [`docs/PAPER-WRITING.md`](docs/PAPER-WRITING.md),
  [`docs/FIRST-READER-REVIEW.md`](docs/FIRST-READER-REVIEW.md), and
  [`docs/SKEPTICAL-EDITOR-REVIEW.md`](docs/SKEPTICAL-EDITOR-REVIEW.md).
- Lean proof development and formal-evidence gates are described in
  [`docs/FORMALIZATION.md`](docs/FORMALIZATION.md).
- Proof completion is governed by
  [`docs/PROOF-AUDIT.md`](docs/PROOF-AUDIT.md), while paper exposition follows
  [`docs/WRITING-PHILOSOPHY.md`](docs/WRITING-PHILOSOPHY.md) and
  [`docs/STYLE.md`](docs/STYLE.md).
- LaTeX work uses the Kicho workflow in
  [`docs/PAPER-WORKFLOW.md`](docs/PAPER-WORKFLOW.md).
- Prefer one shared author-style profile reached through the published
  [math-paper-skills](https://github.com/yoshito-ishiki-math/math-paper-skills)
  package or an equivalent skill. Keep personal settings private and only
  profile pointers and paper-specific overlays in each harness. See
  [`docs/STYLE.md`](docs/STYLE.md).
  Input-bound proof, writing, and owner-check records are described in
  [`docs/REVIEW-RECORDS.md`](docs/REVIEW-RECORDS.md).
- [`PAPERS.md`](PAPERS.md) indexes the independently numbered manuscript
  directories `paper1/`, `paper2/`, and so on.
- The fictional canonical state begins at
  [`threads/INDEX.md`](threads/INDEX.md).

## Prerequisites

Git records durable checkpoints. The included Python and PDF utilities run
through `uv`, which installs their locked Python packages.

| Feature | Owner-installed command-line tools |
|---|---|
| Repository workflow | `git` |
| Python and PDF utilities | `uv` |
| LaTeX paper workflow | `kicho` |
| Lean formal verification | `elan` (project-pinned Lean and Lake) |
| arXiv downloads | `curl` |
| zbMATH/MathSciNet metadata | `curl`; MathSciNet subscription optional |
| OCR | `ocrmypdf`, `tesseract`, and any needed Tesseract language data |
| DjVu preparation and tests | `djvused`, `djvutxt`, `ddjvu`, and `c44` (provided by DjVuLibre) |

`uv sync` installs PyMuPDF, FontTools, and PyYAML from `uv.lock`. PyYAML reads
the formalization manifests checked by the research lint. OCR and DjVu tools
are optional. Run the preflight below to see which features are available on
the current machine.

On macOS with Homebrew, install the supported toolchain with:

```bash
brew install uv ocrmypdf tesseract djvulibre
```

Homebrew's Tesseract package includes English data. Install all additional
language models only when needed:

```bash
brew install tesseract-lang
```

Kicho is a separate prerequisite for work under `paperN/`. Its availability is
checked with `kicho doctor`.

To prepare the environment and run the tests:

```bash
uv sync --locked
uv run python tools/literature_preflight.py
uv run python -m unittest discover -s tests
```

`uv sync --locked` creates a repository-local `.venv` and installs exactly the
versions recorded in `uv.lock`. Run the included Python utilities through
`uv`. This repository configures uv to keep its persistent cache in
`.uv-cache/` rather than the user-level cache. Both `.uv-cache/` and `.venv/`
are local and ignored by Git.

For routine record checks:

```bash
uv run python tools/status.py
uv run python tools/research_lint.py
```

Missing or stale review records are migration warnings in the ordinary check.
Use `uv run python tools/research_lint.py --strict` for manuscript readiness.
It checks active theorem labels against the claim map and uses the project's
Lean compiler for declarations advertised in a formalization manifest.
The read-only `tools/review_snapshot.py` prints pending record templates; it
does not approve reviews or change claim status.

For a pinned Lean project, reuse an already prepared dependency graph before
downloading mathlib again:

```bash
uv run python tools/lean_bootstrap.py \
  --project formalizations/<thread>/<project>
```

Add `--fetch` only for the first project on a new pinned graph. The command
keeps each `.lake` workspace independent while using copy-on-write snapshots to
share unchanged physical storage. See
[`docs/FORMALIZATION.md`](docs/FORMALIZATION.md).

Record the present state of an active durable Lean project with:

```bash
uv run python tools/lean_progress.py \
  --project formalizations/<thread>/<project> \
  --write \
  --target <thread>:<claim-id>
```

Add `--build` to run and record the project build. The generated `PROGRESS.md`
is a resumable work-state record, not proof evidence.

## Repository map

| Path | Purpose |
|---|---|
| `AGENTS.md` | Authoritative session contract: boot, authority, evidence, records, and safety |
| `CLAUDE.md` | Claude entry point forwarding to the authoritative session contract |
| `docs/PROJECT-FOUNDATIONS.md` | Optional shared mathematical conventions and scope guards, with primary claim pointers |
| `STEERING.md` | Current directions that genuinely apply across research threads |
| `docs/` | Owner guide and focused workflow policies |
| `templates/` | Optional starting shapes for new records |
| `threads/` | One fictional thread showing present-facing canonical state |
| `examples/` | A worked conversation-to-checkpoint walkthrough |
| `lib/` | Maintained reusable research code in any language or system |
| `experiments/` | One-off programs organized by research thread |
| `data/` | Ignored local machine-readable outputs and certificates, with a tracked usage guide |
| `results/` | Human-readable summaries paired with durable outputs |
| `formalizations/` | Pinned durable Lean projects organized by research thread |
| `PAPERS.md` | Stable manuscript-number index |
| `paperN/` | Independent Kicho manuscript projects, edited only on explicit owner request |
| `agents/` | Focused review roles for proof, writing, field conventions, and referee simulation |
| `briefings/` | Optional interface for collaborators without repository access |
| `references/` | Ignored local source workspace with a tracked usage guide |
| `.research-scratch/` | Ignored disposable workspace created only when needed |
| `tools/vocab/` | Optional upstream vocabulary diagnostics |
| `tools/` | Research records, briefings, literature acquisition, Lean bootstrapping, preparation, and catalog utilities |
| `tests/` | Offline unit tests for the reusable harness tools |

## Design principles

1. Conversation controls the work; the owner does not operate the harness.
2. Load only the context the current task needs.
3. Scope, evidence strength, significance, and publication authority are
   separate decisions.
4. Continue while a credible next step has worthwhile expected value.
5. Keep fluid work in scratch; preserve only coherent durable packages.
6. Let canonical state describe the present and Git preserve history.
7. Treat opportunities as a map, not an assignment queue.
8. Keep mathematical evidence, expository quality, and LaTeX operations as
   distinct review gates.

Computational work can use GAP, SageMath, Mathematica, Macaulay2, Magma, Lean,
Python, Julia, Rust, or other systems appropriate to the project. Record the
chosen backends in [`docs/ENVIRONMENT.md`](docs/ENVIRONMENT.md), and record the
software and version when a result depends on them. Machine-readable outputs
under `data/` stay on local disk; the tracked record of a computation is its
manifest in `results/`.

A Lean computation follows the computational-evidence rules. Formal proofs also
require the kernel, trust, and informal-alignment gates in `docs/FORMALIZATION.md`.

This is a working template, not a fixed configuration. When starting a real
project, agents should replace the fictional thread and adapt the session
contract, terminology, records, tools, and environment guidance to the owner's
working practices and the actual repository. The owner can describe preferences
in ordinary conversation; the agent should turn them into scoped repository
changes rather than requiring the owner to configure the harness manually.

The template is available under the [`MIT License`](LICENSE).
