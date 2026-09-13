# Briefings

This directory supports optional collaboration with agents or mathematicians
who do not have repository access.

- `outbound/` holds self-contained delegated questions assembled from relevant
  thread state, cited evidence, and any applicable shared foundations, rather
  than from memory.
- `inbound/` holds responses or transcripts with source provenance.
- `templates/` contains starter documents for both directions.

An inbound response is not automatically evidence. Audit it and absorb any
durable contribution through the relevant thread’s note and canonical state.
See [`docs/COLLABORATION.md`](../docs/COLLABORATION.md).

Create an outbound briefing from canonical state with:

```bash
uv run python tools/create_briefing.py THREAD \
  --question "State the exact delegated question"
```

Use `--stdout` to preview without writing a file.
