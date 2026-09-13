# Formal verification: <short title>

Date: <YYYY-MM-DD HH:MM:SS timezone>

Agent: <agent identifier>

Canonical claim: `<thread>:<claim-id>`

Formal project: [`<project>`](../formalizations/<thread>/<project>/)

Manifest: [`formalization.yaml`](../formalizations/<thread>/<project>/formalization.yaml)

## Formal statement

Theorem: `<fully.qualified.theorem>`

Source: [`<file.lean>`](../formalizations/<thread>/<project>/<file.lean>)

State the formal theorem in readable mathematical language and identify the
Lean declarations representing its main objects.

## Informal alignment

Compare the formal statement with the exact canonical claim: hypotheses,
quantifiers, conventions, scope, and conclusion. State any omitted direction or
restriction explicitly.

Verdict: pending

## Verification

- Pinned Lean toolchain: `<leanprover/lean4:vX.Y.Z>`
- Dependency revisions: `<from lake-manifest.json>`
- Manifest declaration/file/axiom entry: `<checked result>`
- Project build: `<command and result>`
- Direct replay: `<command and result>`
- Placeholder scan: `<scope, command, and result>`
- Axiom query: `<command and compiler output>`

## Trust boundary

Describe the Lean kernel, declared axioms, classical principles, generated or
native code, imported libraries, and any additional trusted components relevant
to the advertised theorem.

## Reproduction

From repository root:

```bash
cd formalizations/<thread>/<project>
lake build
lake env lean <path-to-file.lean>
```

Record any additional deterministic steps and the expected output.

## Canonical implications

- <claim and ledger changes justified by this verification>
