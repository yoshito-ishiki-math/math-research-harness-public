# Tool environment

The included utilities use Python through `uv` plus ordinary command-line
tools.

## Computational backends

Record here the engine or engines this project computes with: what each one
owns, how it is invoked, which versions are pinned, and what preflight checks
it before a session depends on it. `docs/COMPUTATIONS.md` explains why that
boundary matters; this file is where the concrete answer lives.

The starter template pins no mathematical backend. When a project adopts one,
add its installation requirements to the table in `README.md`, describe its
invocation here, and add a preflight command alongside
`tools/literature_preflight.py` so that a session can check availability
without starting real work.

## Base requirements

Install `uv` to run the bundled Python utilities. Run `uv sync` to install
PyMuPDF, FontTools, and PyYAML from `uv.lock`; PyYAML is used for checked Lean
formalization manifests. The arXiv fetcher and the zbMATH/MathSciNet bibliography
helper require `curl`. Using the same system HTTPS client avoids
certificate-store differences between Python installations. The arXiv helper
performs no search and fetches one known item at a time.

The project configures uv's persistent cache at `.uv-cache/`. This keeps cache
writes inside the repository on restricted workspaces where the default
user-level cache may be unavailable. The cache is ignored by Git and may be
deleted safely when it needs to be rebuilt.

## PDF support

Synchronize the declared Python dependencies:

```bash
uv sync
```

This provides native PDF text extraction and page rendering.

Run the offline unit and local integration tests:

```bash
uv run python -m unittest discover -s tests
```

## Optional scan and DjVu support

OCR and DjVu preparation use external programs when those modes are requested:

- OCR: `ocrmypdf` and `tesseract`;
- DjVu metadata/text: `djvused` and `djvutxt`;
- DjVu rendering for OCR: `ddjvu`.

The DjVu integration test also uses `c44` to construct its fixture. It is not
needed for normal source preparation. Tests whose system tools are unavailable
are skipped.

The preflight reports what is available without installing, building, or
starting anything:

```bash
uv run python tools/literature_preflight.py
```

Missing optional components do not prevent the rest of the harness from being
used.

## Adding dependencies

Agents may add a suitable maintained Python package when a concrete task
benefits from it; prefer a dependable existing library to reimplementing a
commodity algorithm. Declare a reusable dependency with `uv add` so that it
enters `pyproject.toml` and `uv.lock`, and keep it only when the measured or
maintenance benefit justifies it.

## Optional Lean formalization support

Lean formal proofs use an owner-installed `elan` toolchain manager. Each durable
project under `formalizations/` pins its exact Lean version in `lean-toolchain`
and its Lake dependencies in the project files and `lake-manifest.json`. Check
the available commands with:

```bash
elan --version
lean --version
lake --version
```

The repository-wide Python tests and research lint do not compile Lean projects.
For an authorized formalization task, run the build and replay commands inside
that project's pinned environment and preserve them in the formal verification
record. See [`FORMALIZATION.md`](FORMALIZATION.md).

Before downloading Lake dependencies, ask the shared bootstrap to reuse an
identical pinned environment when one is available:

```bash
uv run python tools/lean_bootstrap.py \
  --project formalizations/<thread>/<project>
```

Use `--fetch` for the first project on a new dependency graph. The optional
environment variable `MATH_RESEARCH_HARNESS_LEAN_CACHE_DIR` selects a shared
writable location across repositories. See the dependency-preparation section
of [`FORMALIZATION.md`](FORMALIZATION.md) for recovery and isolation details.

## Bibliographic services

zbMATH Open access requires the user to accept the provider's API terms. The
helper accepts either the explicit `--accept-zbmath-terms` flag or
`ZBMATH_API_TERMS_ACCEPTED=1`. Set an informative
`RESEARCH_HARNESS_USER_AGENT` containing a contact address for sustained real
use.

MathSciNet metadata access requires a subscription. If browser-style remote
access requires a cookie, pass it through `MATHSCINET_COOKIE` only for the
command that needs it. The helper never writes that value to disk. A denied
MathSciNet request does not affect the zbMATH or local-source workflows.
