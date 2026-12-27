# Math Research Harness

[English README](README.md)

Math Research Harness は、所有者の指示に基づいて AI エージェントと数学研究を進めるための出発点です。会話、数学的証拠、文献、計算、作業中のメモ、永続的な研究記録、正準状態、Git のチェックポイントを整理します。

収録されている `sample-inquiry` は使い方を示すための架空サンプルです。`Property P`、`Condition A`、`setting S` などはプレースホルダーであり、実際の数学的主張ではありません。

**v0.4.0** では、距離記号と語をハイフンでつないだ表現を点検候補に加えました。[点検票](docs/WRITING-COMPLIANCE.md#日本語での使い方)の根拠が行番号や完了語だけの場合も検出します。[証明・対訳・引用の監査](docs/SKILLS.md)の使い分けも追記しました。

**v0.3.1** ではarXivの更新時に空の応答やHTMLで原本を置き換えるのを防ぎ、文献監査でハッシュの欠落や書誌情報と索引の不一致を検出します。

**v0.3.0** で[英語・日本語の原稿の規約点検](docs/WRITING-COMPLIANCE.md#日本語での使い方)を追加しました。執筆者が初稿後に規則を読み直し、候補と修正の影響を点検します。全稿の点検漏れや原稿変更後の古い点検票は `--strict` で検出します。配布時の架空原稿はスキルを導入せずに試せます。

## 最初に読むもの

- エージェント向けの正式な作業規約は [`AGENTS.md`](AGENTS.md) です。Claude も [`CLAUDE.md`](CLAUDE.md) を経由して同じ規約を使います。
- 複数の研究 thread に共通する数学的前提は [`docs/PROJECT-FOUNDATIONS.md`](docs/PROJECT-FOUNDATIONS.md) にあります。
- 所有者向けの使い方は [`docs/OWNER-GUIDE.ja.md`](docs/OWNER-GUIDE.ja.md) にあります。
- 会話から研究記録を更新する例は [`examples/WORKED-SESSION.md`](examples/WORKED-SESSION.md) にあります。
- 文献調査の手順は [`docs/LITERATURE.md`](docs/LITERATURE.md) にあります。zbMATHから出典付き書誌情報を取得する方法と、MR番号を使ってMathSciNetからBibTeXを取得する任意機能も説明しています。
- 計算結果を再現可能な形で保存する方法は [`docs/COMPUTATIONS.md`](docs/COMPUTATIONS.md) にあります。
- Leanによる証明作成と形式的証拠の判定は [`docs/FORMALIZATION.md`](docs/FORMALIZATION.md) にあります。
- 証明の完成判定は [`docs/PROOF-AUDIT.md`](docs/PROOF-AUDIT.md) に従います。
- 論文の文章は [`docs/WRITING-PHILOSOPHY.md`](docs/WRITING-PHILOSOPHY.md) と [`docs/STYLE.md`](docs/STYLE.md) に従って確認します。
- 著者共通のスタイルは、同時公開の [math-paper-skills](https://github.com/yoshito-ishiki-math/math-paper-skills) などの共通skillを入口として、一つのプロファイルに集約することを推奨します。各ハーネスには参照先を、各原稿には原稿固有の指定だけを置きます。公開skillは個人設定を含まないため、実際のプロファイルは私有のskill拡張または共通ファイルで管理し、公開リポジトリへコミットしません。読み込み方法は [`docs/STYLE.md`](docs/STYLE.md) を参照してください。確認した版に結び付ける証明・執筆・著者確認の記録は [`docs/REVIEW-RECORDS.md`](docs/REVIEW-RECORDS.md) に従います。
- LaTeX 論文の操作には [`docs/PAPER-WORKFLOW.md`](docs/PAPER-WORKFLOW.md) の Kicho ワークフローを使います。
- [`PAPERS.md`](PAPERS.md) は、`paper1/`、`paper2/`、…という独立した論文ディレクトリの一覧です。
- 架空サンプルの正準状態は [`threads/INDEX.md`](threads/INDEX.md) から確認できます。

## 必要なツール

Git は研究の永続的なチェックポイントを記録します。付属する Python・PDF ツールは `uv` 経由で実行し、依存パッケージのバージョンは `uv.lock` で固定します。

| 機能 | PC に導入するコマンドラインツール |
|---|---|
| リポジトリ管理 | `git` |
| Python・PDF ツール | `uv` |
| LaTeX 論文ワークフロー | `kicho` |
| Lean形式検証 | `elan`（LeanとLakeの版は各projectで固定） |
| arXiv からの取得 | `curl` |
| zbMATH・MathSciNet書誌情報 | `curl`。MathSciNet購読は任意 |
| OCR | `ocrmypdf`、`tesseract`、必要な Tesseract 言語データ |
| DjVu の準備とテスト | `djvused`、`djvutxt`、`ddjvu`、`c44`（DjVuLibre に収録） |

OCR と DjVu のツールは、その形式の資料を扱わない場合は任意です。

### macOSでの導入

Homebrew を使う場合は次を実行します。

```bash
brew install uv ocrmypdf tesseract djvulibre
```

Homebrew の Tesseract 本体には英語データが含まれます。すべての追加言語モデルが必要な場合は、別途次を実行します。

```bash
brew install tesseract-lang
```

Kicho は `paperN/` で論文作業をするときに必要な独立ツールです。導入状態は次で確認します。

```bash
kicho doctor
```

## 初期セットアップと検証

リポジトリのルートで次を実行します。

```bash
uv sync --locked
uv run python tools/literature_preflight.py
uv run python -m unittest discover -s tests
```

`uv sync --locked` はリポジトリ内に `.venv` を作り、`uv.lock` に記録された PyMuPDF、FontTools、PyYAMLを正確なバージョンで導入します。PyYAMLはresearch lintがLean形式化manifestを読むために使います。付属 Python ツールは `uv run` 経由で実行してください。このリポジトリでは、uvの永続キャッシュをユーザーディレクトリではなく `.uv-cache/` に保存します。`.uv-cache/` と `.venv/` はローカル専用で、Gitには記録されません。

日常的な研究状態の確認には次を使います。

```bash
uv run python tools/status.py
uv run python tools/research_lint.py
```

確認記録の不足や版の不一致は、日常の検査では警告になります。原稿の完成判定には `uv run python tools/research_lint.py --strict` を使い、必要な確認記録を揃えます。`tools/review_snapshot.py` は未確認の記録ひな形を出力するだけで、合格判定や証拠状態の変更は行いません。

厳格検査では、本文に読み込まれる定理のラベルと主張対応表を照合します。Lean の形式化記録がある場合は、指定された各ソースをプロジェクトの Lean で検査し、完全修飾名がそのファイルで宣言されていることを確認します。

版を固定したLean projectでは、mathlibを再取得する前に、同じ依存グラフの
準備済み環境を再利用できます。

```bash
uv run python tools/lean_bootstrap.py \
  --project formalizations/<thread>/<project>
```

新しい固定版を最初に準備するときだけ `--fetch` を追加します。各projectの
`.lake` は独立したまま、コピーオンライトsnapshotによって変更されていない
実データを共有します。詳しくは
[`docs/FORMALIZATION.md`](docs/FORMALIZATION.md) を参照してください。

作業中の永続Lean projectでは、現在の進捗を次のように記録します。

```bash
uv run python tools/lean_progress.py \
  --project formalizations/<thread>/<project> \
  --write \
  --target <thread>:<claim-id>
```

実際にbuildして結果も記録する場合は `--build` を追加します。生成される
`PROGRESS.md` は中断後に作業を再開するための現在状態であり、証明の証拠では
ありません。

## ディレクトリ構成

| パス | 役割 |
|---|---|
| `AGENTS.md` | 起動手順、権限、証拠、記録、安全性を定める正式な作業規約 |
| `CLAUDE.md` | Claude を正式な作業規約へ案内する入口 |
| `docs/PROJECT-FOUNDATIONS.md` | 複数 thread に共通する、短く安定した数学的前提 |
| `STEERING.md` | 複数 thread に適用される現在の所有者方針 |
| `docs/` | 所有者向けガイドと個別ワークフロー |
| `templates/` | 研究記録を新規作成するときの雛形 |
| `threads/` | 現在の正準研究状態。架空サンプルを1件収録 |
| `examples/` | 会話からチェックポイントまでの作業例 |
| `lib/` | 再利用可能な研究コード |
| `experiments/` | thread ごとの一回限りの実験コード |
| `data/` | 機械可読な計算結果と証明書 |
| `results/` | 計算結果の人間向け説明 |
| `formalizations/` | threadごとに整理した、版固定済みの永続Lean project |
| `PAPERS.md` | 変更しない論文番号の一覧 |
| `paperN/` | 明示的に許可された場合だけ編集する、独立したKicho論文領域 |
| `agents/` | 証明、文章、分野慣習、査読を担当するレビュー役割 |
| `briefings/` | リポジトリへアクセスできない協力者との受け渡し |
| `references/` | Git 管理外のローカル文献作業領域 |
| `.research-scratch/` | Git 管理外の使い捨て研究領域 |
| `tools/` | 文献取得・Lean環境準備・カタログ管理ツール |
| `tests/` | ハーネス用ツールのオフラインテスト |

## 設計原則

1. 作業範囲は設定ファイルではなく、所有者との通常の会話で決まります。
2. 現在の仕事に必要な文脈だけを読み込みます。
3. 作業範囲、証拠の強さ、研究上の重要性、論文掲載の許可を分けて扱います。
4. 範囲内に有望な次の一手がある間は研究を継続します。
5. 流動的な作業は scratch に置き、まとまった成果だけを永続化します。
6. 正準状態には現在を記録し、履歴は Git に保存します。
7. 研究機会は命令待ちのキューではなく、非網羅的な方向地図として扱います。
8. 数学的証拠、論文文章の品質、LaTeX 操作を独立した品質ゲートとして扱います。

計算研究には GAP、SageMath、Mathematica、Macaulay2、Magma、Lean、Python、Julia、Rust など、研究対象に適したシステムを利用できます。結果がソフトウェアに依存する場合は、使用したソフトウェアとバージョンを記録します。Leanによる有限計算は計算証拠として扱い、形式証明を主張する場合は、さらに `docs/FORMALIZATION.md` のカーネル・信頼境界・非形式的命題との一致確認を通します。公開対象とするLean定理は、検査対象の `formalization.yaml` でソースファイルとaxiom記録へ対応付けます。

このリポジトリは固定設定ではなく、実際の研究プロジェクトへ適応させるための作業用テンプレートです。エージェントは所有者との会話と既存リポジトリから作業方法を学び、規約、用語、記録、ツール、実行環境を調整します。所有者が設定ファイルを直接操作する必要はありません。

このテンプレートは [`MIT License`](LICENSE) の下で提供されています。
