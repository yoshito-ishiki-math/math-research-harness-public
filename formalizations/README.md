# Durable formalizations

Store maintained Lean projects at
`formalizations/<thread>/<project>/`. Each project pins its own Lean toolchain
and Lake dependencies and contains the production theorem files needed to
replay its verification.

Every durable verified project also contains `formalization.yaml`, adapted from
[`templates/FORMALIZATION.yaml`](../templates/FORMALIZATION.yaml). Its
`status.main_results` entries map the exact advertised Lean declarations to
their source files, zero placeholder counts, compiler-visible axioms, and any
real comparator configuration. The claim's formal verification note names the
same project and theorem; repository lint checks this chain.

Do not put disposable probes here; use `.research-scratch/<thread>/<session>/`.
Do not commit project-local `.lake/` build state.

Before a direct `lake update`, run:

```bash
uv run python tools/lean_bootstrap.py --project formalizations/<thread>/<project>
```

This restores an independent copy-on-write dependency tree when the same pinned
Lean and Lake graph has already been prepared. Use `--fetch` for a new graph and
follow [`docs/FORMALIZATION.md`](../docs/FORMALIZATION.md) for incomplete-download
recovery. The shared cache is only an optimization and does not replace the
project's committed pins.

While a project is active, keep its current Lean-operational handoff in
`PROGRESS.md`:

```bash
uv run python tools/lean_progress.py \
  --project formalizations/<thread>/<project> \
  --write \
  --target <thread>:<claim-id>
```

Add `--build` to record an actual build result. Human-written sections are
preserved while the source, declaration, placeholder, dependency, and Git
snapshot is refreshed. This file is active state, not formal evidence.

The project code is not by itself a complete evidence record. Link a durable
note based on
[`templates/FORMALIZATION-SUMMARY.md`](../templates/FORMALIZATION-SUMMARY.md)
from the corresponding claim, and follow
[`docs/FORMALIZATION.md`](../docs/FORMALIZATION.md) before assigning
`verified-formally`.
