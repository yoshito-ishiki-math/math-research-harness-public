# Public distribution

## Origin and scope

Based on the public `haruhisa-enomoto/math-research-harness` default branch at
`5235064d84e75f2ab1a2426e1fc74087f0bb8f7a`. Original MIT licensing and attribution are preserved.
Local enhancements were transferred as file changes onto that public history;
private development commits and branches were not imported.

## Included enhancements

- English and Japanese writer checks with a per-rule record and strict validation.
- Claim and review-record validation, provenance-aware bibliography acquisition.
- Lean manifest, trust/alignment, dependency reuse, and progress workflows.
- Numbered Kicho manuscript workspaces, proof/exposition separation, Japanese guides.
- Upstream catalog lookup, citation discovery, and vocabulary tools retained;
  shared vocabulary tooling now lives under `tools/vocab/`.

## Excluded material

Personal author profiles, manuscript corpora and quotations, derived vocabulary
data, real research records, machine-specific paths, credentials, private logs,
and local development history are excluded. Examples are upstream fictional
fixtures or newly written synthetic tests. Public account identity remains
visible through GitHub hosting and noreply commit metadata.

## Customization

Store personal configuration, source material, and generated evidence outside
this public checkout or in explicitly ignored private locations. Ignoring a file
does not remove it from existing history. Review additions before future pushes.
The vocabulary checker can include private source excerpts in its reports.
Git ignores the standard report filenames throughout the template.

## Validation limits

Repository tests check software behavior and record consistency, not mathematical
correctness. Corpus tests use synthetic text. Paragraph helper checks do not
certify all LaTeX classes or margin layouts. Kicho, Lean, and external literature
services require their own project-specific setup and validation.

## Release checks

Version 0.4.0 passed 117 tests, both ordinary and strict sample lint, and the
strict sample claim catalog audit. New tests exercise math delimiters, focused
ranges, reasons for decisions and changes to the installed writing rules.

Version 0.3.1 passed 113 tests, ordinary and strict sample lint, and the
strict sample claim catalog audit. The five new offline tests exercise
arXiv source replacement, resource hashes, and catalog freshness.

Version 0.3.0 passed all 108 repository tests, including 11 writer-check tests.
The checks cover scope, language selection, changes to rules and active inputs,
unresolved includes, and evidence locations. This release uses the same
fictional manuscript as the baseline release.

The baseline release passed 97 repository tests, including replay of a pinned Lean dependency after
its branch advanced, compiler checks of qualified declaration names, and OCR
of mixed digital and scanned pages. The sample passes ordinary and strict
research-record lint and the strict claim-catalog audit. Its ten manuscript
input hashes also match before and after Kicho archive and submission.
The release file scan found no configured personal identifiers, local home paths,
private-key blocks, or recognized access-token patterns. This scan is bounded
by its patterns; it is not a guarantee about arbitrary future additions.
