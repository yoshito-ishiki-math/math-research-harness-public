# Paper-writing skills

Select one language package for each manuscript. The core skills require 0.3.0 or a
compatible newer version. Keep the skill directories together so their
relative links resolve. The writer and checker work in the same context.
Use the reader only for explicitly delegated independent review.

| Language and installation | Draft or revise | Check rules | Independent reading |
|---|---|---|---|
| [English](https://github.com/yoshito-ishiki-math/math-paper-skills) | `write-research-paper` | `check-research-paper-compliance` | `read-research-paper` |
| [Japanese](https://github.com/DempaComm/japanese-math-skills) | `write-japanese-math` | `check-japanese-math-compliance` | `read-japanese-math` |

Use the installation instructions in the selected package. Link the skill
directories from one stable checkout or install the corresponding plugin.
Keep the sources outside this repository. For a plugin or a custom location,
point the [record command](WRITING-COMPLIANCE.md) at the same installation
that the writer actually reads.

The writer owns `references/mandatory-rules.md`. Read it and the applicable
references before writing. After drafting, reopen them and invoke the checker
to inspect each rule, account for exceptions and verify repairs. A request to
check a manuscript without editing it can start directly with the checker.

Both 0.4.0 packages also include three optional read-only audits. Install
one copy of each when linking skills by hand. Use `audit-mathematical-proof`
to examine a proof and its dependencies, `audit-math-translation` to compare
two editions and `audit-math-citations` to check uses against sources.
For combined requests, share locations and report each judgment separately.
Follow [the proof audit](PROOF-AUDIT.md) before relying on a proof.
An inventory alone cannot establish any of these judgments.

For author style, prefer this shared package or an equivalent common skill as
the entry point for one author-wide profile. Keep only its designation and
paper-specific overlays in each harness, following [`STYLE.md`](STYLE.md).
The English package contains a neutral guide; actual personal preferences belong
in a private shared profile or private skill customization, not this public fork.

A skill supplements the session contract in `AGENTS.md`. It never creates edit
authority, and it does not replace this repository's own policies. What stays
here is the local overlay: authorship rules, manuscript state, the vocabulary
checker and its corpus under `tools/` and `tools/vocab/`, compilation gates,
and publication conventions. Those are host-specific and are not part of the
portable package.

If a task exposes a gap in the portable exposition standard, review protocol,
or workflow, report it rather than editing the checkout from inside a research
session.
