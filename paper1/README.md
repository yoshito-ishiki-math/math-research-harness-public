# Live paper workspace: paper1

Use this directory only when the owner explicitly authorizes paper writing or
editing. A research result, durable note, canonical checkpoint, or standalone
report does not independently authorize changes here.

This workspace uses the standard English Kicho project layout. From this
directory, validate and compile it with:

```bash
kicho check
kicho build
```

Replace the placeholder paper content only after paper work is authorized.
Follow [`docs/PAPER-WORKFLOW.md`](../docs/PAPER-WORKFLOW.md) for the evidence,
writing-review, build, and submission gates.

This manuscript's permanent creation-order identifier is `paper1`. Its working
title and status are registered in [`PAPERS.md`](../PAPERS.md). Do not rename
the directory if the title, status, or intended venue changes.

Map load-bearing theorem labels to canonical research claims in
[`CLAIMS.md`](CLAIMS.md). Kicho's generated `build/`, `dist/`, `archives/`, and
`submission/` directories remain local and are not committed by default.
