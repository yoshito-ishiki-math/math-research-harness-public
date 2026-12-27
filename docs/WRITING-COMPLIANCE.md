# Writer checks for a mathematics manuscript

[日本語での使い方](#日本語での使い方)

The writer handles drafting, a separate reading for each concern, repairs
within scope and a final check in one request. A check-only request leaves
the manuscript and durable records untouched. A strictly local edit can use
temporary notes on the applicable rules and affected uses. A whole-paper
completion claim needs a current whole-paper record.

## Select the inputs

Use the [matching package](SKILLS.md) for the manuscript. `WRITING.yaml` in
the harness root defaults to English. The writer can set `language: ja` in
`paperN/WRITING.yaml` for a Japanese manuscript. Choose from the actual
manuscript and owner instructions. Do not make the owner manage the steps.

- The command looks for the writer and checker together under `~/.agents/skills`,
  `~/.codex/skills`, then `~/.claude/skills`. For a plugin or a custom checkout,
  set `MATH_WRITING_SKILLS` to its `skills` directory. If the two packages
  live separately, `MATH_WRITING_SKILLS_JA` or `MATH_WRITING_SKILLS_EN`
  takes precedence for that language. Use the same installation as the agent.
- Set `example_vocabulary: true` only for English manuscripts adopting the
  optional example profile’s restrictions on `give` and `suppose`. Each
  occurrence still needs interpretation.
- The paper’s scalar settings override the root defaults. Both `writing_files`
  lists contribute repository-relative paths to supplementary sources, figures,
  local criteria or decision files. Use `MATH_WRITING_PROFILE` for an external
  profile file. The record includes its hash through the input fingerprint
  and omits its local path and text.
- The fingerprint covers manuscript source files tracked by
  [review snapshots](REVIEW-RECORDS.md), reachable literal inputs, the selected
  policy files, the skills’ Markdown and YAML guidance except command-only
  `references/validation.md`, and local style, workflow and writing guides.
  It includes `docs/STYLE.local.md`, `paperN/STYLE.md` and
  `paperN/AUTHOR-PROOF-DECISIONS.md` when present. List further inputs explicitly.

## Record decisions on the current text

Run commands from the harness root. Substitute the actual paper number for
`paper1`. An invocation with neither mode prints an overview. The following
commands create a private temporary file and print its path.

```sh
record=$(mktemp)
uv run python tools/writing_compliance.py --paper paper1 --template > "$record"
printf '%s\n' "$record"
```

Read the writer’s `references/mandatory-rules.md` and the applicable detailed
references before writing and again after drafting. Each bullet with the
form `- **pass.name** Rule text` becomes a separate pending decision. Review
structure, proof exposition, voice, notation, sources and typesetting in
separate passes, including rules with zero candidates. Batch necessary builds.

1. Record the actual `reviewer` and ISO `date` (YYYY-MM-DD). Keep the generated
   fields, rule text and candidate keys intact.
2. For every entry in `checks` choose `checked`, `exception` or `n/a`.
   Record the scope and findings in `evidence`. A checked item needs a real,
   in-scope `path:line` from `sources` and an explanation, for example
   “`paper1/main.tex:27` introduces the notation used in the next lemma.”
   Replace the illustrative location with the one actually checked. Explain
   the authority for an exception or why the rule does not apply.
   A list of locations or a stock response such as “checked, no issues”
   gives no reason. The validator rejects common placeholders. The writer
   judges the substance.
3. Always check `scope.local` and `regression.uses`. List the local rules and
   decisions applied. Trace findings to fixes and downstream uses, or explain
   what was rechecked with no changes.
4. Read each `candidates` occurrence at its file, line and column. Mark a
   justified retained occurrence `false-positive` (for instance an overline
   denoting conjugation) or `exception` with reasons. Leave unresolved items
   `pending`. After repairs regenerate from the final text, revisit affected
   decisions and carry the repair history into `regression.uses`. Never
   substitute a new hash for a new check.

`metric-hyphen` marks compounds such as `$p$-開球` and `\(d_X\)-open ball`.
Read the definition of the symbol and apply the selected writing rules.
For example, `$G$-delta` can name a class of sets. The scanner pairs inline
math delimiters within each file and skips numeric coefficients and common
epsilon-net expressions. Look for split inputs and custom notation manually.
Finder metadata (`.DS_Store`) is outside the Markdown and YAML rule inputs.

Verify the completed temporary file with the same scope.

```sh
uv run python tools/writing_compliance.py --paper paper1 --check "$record"
```

For a local check add the same repeatable `--focus paper1/main.tex:10-20`
options to both commands. A path without a range selects a whole file. Include
affected uses. A focused record cannot satisfy whole-paper validation.
All line numbers are one-based. A change in the inputs also invalidates a
focused record.

After a full authorized check, preserve any prior record privately, then place
the verified file at `paper1/reviews/writing-compliance.json`. The default
`--check` reads it. Keep these records private. The supplied ignore rule
excludes the standard filenames. A fresh checkout needs the corresponding
private records or a new authorized check.

## Completion and limits

`--check` exits with 0 for a consistent record, 1 for an incomplete or stale
one and 2 for input or format errors. `uv run python tools/research_lint.py`
warns about missing, incomplete and stale records. Adding `--strict` makes
these errors. It checks every configured live manuscript. An older workspace
can opt in with the root or paper policy. An existing record is always checked.
Only the unchanged, unmapped `paper1` sample with no paper policy or record
is exempt in the distributed template.

The scanner follows literal inputs and masks comments, verbatim examples and
inactive literal branches. It flags possible missing term emphasis, headings
inside proofs, unfinished environments, overlines, index conventions and
scales. Unresolved inputs block completion. Arbitrary macro expansion,
dynamic inclusion, definitions in prose, actual mathematical meaning and
the truth of a written justification require human or agent reading. Check
dependencies against the actual build. A consistent record cannot certify
correctness, novelty, independent review, or any claim-level verdict.

## 日本語での使い方

[日英のスキル一覧](SKILLS.md)から対象言語の執筆用と規約点検用を一緒に導入します。
日本語原稿なら執筆者が `paperN/WRITING.yaml` に `language: ja` を設定します。
プラグイン版を使うときは、実際に読んだ二つのスキルが並ぶ `skills` ディレクトリを
`MATH_WRITING_SKILLS_JA` で指定できます。英語版は `MATH_WRITING_SKILLS_EN` です。
外部の著者指定ファイルは `MATH_WRITING_PROFILE`、原稿外の図や追加の規則は
`writing_files` に含めます。英語の例示プロファイルの語彙制限は選択制です。

1. 執筆前に必須規則、詳細資料、原稿固有の判断を確認します。初稿後に資料を開き直し、
   同じ執筆者が構成、証明、文体、記法、引用、組版を順に読みます。依頼者が工程ごとに
   指示を出す必要はありません。点検だけの依頼では原稿と永続記録を変更しません。
2. 上の `--template` で未記入の点検票を一時ファイルに保存し、実際の点検者と日付を
   `reviewer` と `date` に記入します。`checks` の各項目を `checked`、`exception`、
   `n/a` で区別し、`evidence` に根拠を記します。`checked` には対象ファイルと
   1始まりの行番号、確認内容が必要です。`scope.local` と `regression.uses` は必ず点検します。
3. `candidates` は文脈を読み、誤検出は `false-positive`、認められた例外は `exception`
   として理由を記します。未解決は `pending` のままにします。修正後は最終版で再抽出し、
   消えた指摘の修正箇所と利用先の再確認結果も `regression.uses` に残します。
4. `--check` で照合します。部分点検では両コマンドに同じ `--focus` を付け、
   一時票を使います。全稿を実際に確認した場合だけ、旧票を保全してから
   `paperN/reviews/writing-compliance.json` に置きます。公開用の履歴には含めません。
   未記入・失効・入力未解決の票は通常検査で警告となり、`--strict` では失敗します。

行番号の列挙や「確認済み、問題なし」だけでは根拠が分かりません。例えば「`paper1/body.tex:4` で定義した閉球の中心と距離を直後の包含式の両辺で照合した」のように書きます。
`metric-hyphen` は `$p$-開球` などを拾います。`$G$-delta` のような例もあるので、記号の意味と適用する規則を確認します。

候補の有無にかかわらず、地の文の定義、定理の分割、式の意味、参照先を確認します。
点検票の整合性、組版の成功、証明の正しさ、独立査読の結果はそれぞれ別に扱います。
