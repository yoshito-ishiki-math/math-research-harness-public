# Author style

This file routes author-style loading. Keep durable author-wide choices in one
shared profile rather than copying them into each research harness. Do not
invent preferences.

## Recommended organization

Use the separately published
[`math-paper-skills`](https://github.com/yoshito-ishiki-math/math-paper-skills)
package, or an equivalent shared author-style skill, as the common entry point
for writing and review across projects. Centralize author-wide prose,
notation-introduction, citation, and source-layout preferences there. The
harness should designate that profile; a manuscript's `STYLE.md` should contain
only paper-specific additions and explicitly scoped overrides.

The public skill's `references/author-style.md` is a neutral configuration guide,
not a personal profile. Maintain the actual profile in a private customization
of the shared skill or in one private external file designated through ignored
`docs/STYLE.local.md` files. Each project should point to the same file, not keep
another copy of its rules. Do not commit personal preferences, corpus excerpts,
or machine-specific paths to the public harness or skills repository.

When an author-wide preference changes, update the shared profile within the
owner-authorized scope. Keep paper-specific decisions with that paper. For an
independent review, issue only the allowed frozen style contract; centralization
does not authorize readers to open private writer records.

## Current profile

Resolve the active author profile before drafting or reviewing. Select the
[language package](SKILLS.md) and read its mandatory rules. For Japanese,
read `write-japanese-math/references/japanese-style.md` and the relevant
usage examples. Apply the current manuscript’s conventions when interpreting
historical examples. For English, when the
`write-research-paper` skill is installed, read its `SKILL.md` and the complete
`references/author-style.md` relative to that skill's actual directory. Use the
skill's declared discovery location, resolving symlinks; do not assume that a
copy in this repository is authoritative. This is the default connection for
the owner's installed skill, not a claim that every user shares that profile.

A project may instead designate a profile in this file or in an ignored
`docs/STYLE.local.md`. Read that designation before resolving the profile. State
the resolved file used in the working report. Do not copy the common rules here.
If a designated profile is unavailable, report the missing path and obtain a
replacement before certifying author-style compliance. When no profile is
designated and the skill is absent, follow `WRITING-PHILOSOPHY.md`, explicit
owner guidance, field conventions, and venue requirements; state that no
author-profile review was possible.

When a profile is kept outside the harness, set `MATH_WRITING_PROFILE` to
that file for the [writer check](WRITING-COMPLIANCE.md). A pointer in a prose
file alone does not track edits to its target.

Read the selected manuscript's `STYLE.md`, when present, as its local overlay.
Keep paper-specific terminology, notation, and introduction-layout choices
there. Paper-specific terminology and layout decisions are not automatically common
author rules. An overlay supplements the profile and does not silently
override an explicit owner rule. Record any newer explicit owner override.

## How to establish the profile

When the owner supplies representative papers or preferences, record stable
decisions in the selected common profile under the headings below, if editing
that profile is authorized. Otherwise report the proposed update without
creating a competing copy. Extract principles rather than copying phrases.

- theorem and proof environment usage;
- definition and notation introduction;
- sentence and paragraph rhythm;
- section architecture and introduction pacing;
- preferred transitions and avoided expressions;
- strength of authorial claims;
- terminology and field conventions;
- citation placement and phrasing; and
- deliberate departures from venue defaults.

For every nontrivial preference, record its source: explicit owner direction,
repeated evidence across named papers, or a venue requirement. A single
incidental phrase is not a durable style rule.

## Conflict order

Mathematical correctness and exact scope come first. Explicit owner direction
then overrides inferred style; venue requirements override preferences where
submission requires it. When style evidence conflicts, describe the variation
instead of forcing a false uniform rule.
