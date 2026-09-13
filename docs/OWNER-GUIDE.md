# Working with the research harness

[日本語版](OWNER-GUIDE.ja.md)

Talk to the agent as you would to a research collaborator. You do not need to
name a mode, fill in a template, manage notes, edit ledgers, or make commits.
The agent infers scope from ordinary language and handles repository mechanics.

## Adapting the template

The included contract, sample thread, workflow documents, and environment notes
are starting points. Describe how you prefer to work, discuss changes with the
agent, or simply work normally and correct mismatches as they appear. The agent
can revise the repository to fit your terminology, policies, tools, execution
environment, and working habits. You do not need to translate those preferences
into configuration files yourself.

## Common interactions

> Catch up on the sample inquiry and tell me what you want to do.

The agent reads the relevant canonical state, proposes a substantive direction,
and waits before beginning a sustained attack.

> That seems worthwhile. Go for it.

The agent begins the proposed investigation and persists beyond the first
superficial failure.

> This route is too narrow. Discuss a pivot.

The agent preserves any durable result, identifies what failed, and proposes a
materially different mechanism.

> Record this as progress.

The agent treats the package as owner-significant and updates canonical state
when appropriate. This does not mean the owner checked its correctness.

> I checked this proof.

The exact checked claim may become `proved/owner-checked`. General praise does
not carry that meaning.

> Prove this in Lean.

For the exact theorem in context, the agent writes the Lean and Lake files in
the repository, pins the toolchain and dependencies, runs the build and replay,
maps the named theorem and source in `formalization.yaml`, and records what
passed. It does not merely paste an untested snippet. This
request does not silently authorize a broader formalization project or paper
editing.

> Put this in the paper.

The agent may edit and compile the live paper. Recording progress, preparing a
research note, or writing a standalone report does not independently authorize
paper editing. Once authorized, the agent works to the portable exposition standard carried
by the paper-writing skill (see [`SKILLS.md`](SKILLS.md)), together with this
repository's conventions in [`PAPER-WRITING.md`](PAPER-WRITING.md) and any
style memo in the paper's thread.

Once paper work is authorized, the agent checks mathematical evidence, proof
completeness, exposition, and LaTeX operations as separate gates. Kicho manages
the project build and submission workflow; a successful build does not certify
the mathematics. See [`PAPER-WORKFLOW.md`](PAPER-WORKFLOW.md).

## What the records mean

- The project foundations file is an optional shared reference for conventions
  and scope or transport guards that recur across substantively different
  threads. The relevant ledger, rather than that file, is the normal
  mathematical entry point.
- Scratch holds disposable reasoning and probes.
- A note preserves one coherent durable package.
- A ledger describes the present research picture in one sitting.
- A claim catalog stores only the strongest current non-subsumed reusable
  statements and their provenance; notes and Git preserve superseded history.
- Active state organizes interacting live routes without becoming evidence.
- Git preserves the evolution between coherent checkpoints.

Correctness and significance remain separate. The owner controls durable
direction and owner-checking; the agent keeps factual state current at the
evidence level actually established.

## Four scopes of work

- A bounded task produces a requested artifact or service without creating a
  broader agenda.
- A directed investigation seriously explores one question or mechanism and
  returns with a result, precise obstruction, useful pivot, or honest
  diminishing-return judgment.
- A full-resolution campaign targets one exact theorem or conjecture. It begins
  after approval of a short target-and-scope contract. Narrow cases and bounded
  computations are progress, not completion.
- A theory-development program grants standing autonomy in an approved
  mathematical territory. It may generate useful definitions, theorems,
  conjectures, examples, and focused subcampaigns.

See [`RESEARCH-MODES.md`](RESEARCH-MODES.md) for the authority boundaries.

## Literature

Source discovery is normally part of an authorized research task. The agent
checks the local catalog first, searches suitable public sources, controls the
version used, and distinguishes finding a related statement from verifying the
exact claim needed.

A claim becomes `proved/literature` only after its statement, assumptions,
scope, and conventions match an identified source. Local possession of a source
does not imply that you knew or endorsed it. See
[`LITERATURE.md`](LITERATURE.md) for the complete workflow.

The harness can obtain bibliographic metadata from zbMATH Open by DOI, arXiv
ID, or zbMATH ID. It can also retrieve BibTeX for a known MR number when the
machine has MathSciNet subscriber access. Provider responses, hashes, licenses,
field provenance, and conflicts with existing values are recorded locally.
Free-form citation matching only proposes candidates; it never silently chooses
a source or upgrades mathematical evidence.

## Computation and collaboration

When computation becomes durable, the agent records its exact scope, command,
versions, conventions, machine-readable output, and human-readable
interpretation. Machine-readable output under `data/` stays on local disk and
is never committed, so the tracked summary in `results/` carries the manifest
needed to regenerate and interpret it. See
[`COMPUTATIONS.md`](COMPUTATIONS.md).

Lean formal proof has an additional evidence gate. `verified-formally` means a
named, placeholder-free production theorem passed recorded kernel and trust
checks and a written audit matched the formal statement to the exact informal
claim. The claim, verification note, manifest declaration, and Lean source must
agree. A successful build alone is not enough, and this status is distinct from
the owner's `proved/owner-checked`. See
[`FORMALIZATION.md`](FORMALIZATION.md).

A lead agent may optionally delegate independent tasks to internal subagents and
remains responsible for auditing and synthesis. The `briefings/` interface
supports collaborators without repository access. Neither mechanism enlarges
the research scope you authorized. See
[`COLLABORATION.md`](COLLABORATION.md).

Ordinary manuscript reviews remain with the lead unless you request an
independent reviewer. The active author profile is loaded through `STYLE.md`.
Missing or stale review records are warnings during migration; paper readiness
requires strict checks and current proof/writing records. Owner-checking also
needs a source for your actual confirmation, never an inferred approval. See
[`REVIEW-RECORDS.md`](REVIEW-RECORDS.md).

## Routine checks

Summarize current thread and claim state:

```bash
uv run python tools/status.py
```

Check canonical records, evidence links, claim dependencies, and paper mappings:

```bash
uv run python tools/research_lint.py
```

After owner authorization, `tools/new_thread.py` creates a durable thread;
preview its targets with `--dry-run`. `tools/create_briefing.py` assembles a
self-contained outbound briefing from canonical state.
