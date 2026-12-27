"""Offline writer checks on temporary synthetic manuscripts and rules."""
from __future__ import annotations

import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import writing_compliance as wc
from tools.research_lint import lint_repository


class WritingTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.paper = self.root / "paper1"
        self.receipt = self.paper / wc.RECEIPT
        self.receipt.parent.mkdir(parents=True)
        self.main = self.paper / "main.tex"
        self.main.write_text("\\begin{document}\n\\input{body}\n\\end{document}\n")
        self.body = self.paper / "body.tex"
        self.body.write_text("A preliminary observation.\nA consequence.\n")
        (self.root / "PAPERS.md").write_text("[paper1](paper1/README.md)\n")
        (self.paper / "CLAIMS.md").write_text("# Map\n")
        (self.paper / "README.md").write_text("# Test manuscript\n")
        (self.root / "threads").mkdir()
        (self.root / "threads/INDEX.md").write_text("# Threads\n")
        self.options = self.root / "WRITING.yaml"
        self.options.write_text("language: en\n")
        self.skills = self.root / "skills"
        for language, (writer, checker) in wc.ROUTES.items():
            for skill in (writer, checker):
                (self.skills / skill).mkdir(parents=True)
                (self.skills / skill / "SKILL.md").write_text(skill)
            ref = self.skills / writer / "references"
            ref.mkdir()
            keys = ["scope.local", "regression.uses"] + [p + ".sample" for p in wc.PASSES[1:-1]]
            (ref / "mandatory-rules.md").write_text(
                "".join(f"- **{key}** Inspect the {language} example.\n" for key in keys))
        env = patch.dict(os.environ, MATH_WRITING_SKILLS=str(self.skills), MATH_WRITING_PROFILE="",
                         MATH_WRITING_SKILLS_JA="", MATH_WRITING_SKILLS_EN="")
        env.start()
        self.addCleanup(env.stop)

    def template(self, *targets):
        return wc.template(self.root, "paper1", targets)

    def codes(self, *targets):
        return sorted(key.split("@")[0] for key in self.template(*targets)["candidates"])

    def complete_fixture(self, *targets):
        record = self.template(*targets)
        record.update(reviewer="Fixture writer", date="2026-10-03")
        for key, item in record["checks"].items():
            item.update(status="checked", evidence=f"paper1/body.tex:1 Synthetic evidence for {key}")
        for item in record["candidates"].values():
            item.update(status="false-positive", evidence="Denotes conjugation in this fixture.")
        return record

    def lint(self, strict=False):
        return [i.severity for i in lint_repository(self.root, strict=strict)
                if i.code == "paper.writing-compliance"]

    def test_lint_warns_strict_blocks_then_invalidates_on_change(self):
        self.assertEqual(self.lint(), ["warning"])
        self.assertEqual(self.lint(True), ["error"])
        self.receipt.write_text(json.dumps(self.complete_fixture()))
        self.assertEqual(self.lint(True), [])
        self.body.write_text("Edited example.\n")
        self.assertEqual(self.lint(True), ["error"])
        self.assertIn("stale or mismatched inputs_sha256", wc.check(self.root, "paper1"))

    def test_sample_exemption_is_exact_and_old_projects_can_opt_in(self):
        public = Path(__file__).resolve().parents[1]
        self.assertFalse(wc.inputs.requires_record(public, "paper1", False))
        self.assertTrue(wc.inputs.requires_record(public, "paper1", True))
        self.options.unlink()
        self.assertFalse(self.lint())
        (self.paper / "WRITING.yaml").write_text("language: ja\n")
        self.assertEqual(self.lint(True), ["error"])

    def test_language_and_optional_example_vocabulary(self):
        self.body.write_text("Suppose we give a definition. Forgive.\n")
        self.assertFalse(self.codes())
        self.options.write_text("example_vocabulary: true\n")
        self.assertEqual(self.codes(), ["give", "suppose"])
        (self.paper / "WRITING.yaml").write_text("language: ja\n")
        record = self.template()
        self.assertEqual(record["language"], "ja")
        self.assertEqual(set(record["skills"]), set(wc.ROUTES["ja"]))
        self.assertFalse(self.codes())

    def test_literal_input_order_masking_and_proof_context(self):
        self.main.write_text(r"""\documentclass{article}
\usepackage{style}
\includeonly{body}
\begin{document}
\include{inactive}
\begin{proof}\include{body}\end{proof}
\end{document}\input{gone}""")
        (self.paper / "style.sty").write_text(r"\newtheorem{df}{Definition}")
        self.body.write_text(r"""% \overline
\iffalse \N \input{missing} \else \subsection{Inside} \fi
\verb|\overline| \begin{verbatim}1/n\end{verbatim}
\begin{df}Term\end{df}\begin{df}\emph{Term}\end{df}
$\mathbb{N}, \{x_n\}_{n=1}^\infty, \frac{1}{n}, 1/n, \overline{a}$
\endinput \N""")
        self.assertFalse(self.template()["unresolved"])
        self.assertEqual(self.codes(), ["closure", "definition-emphasis", "naturals",
                                        "one-based", "proof-heading", "scale", "scale"])
        self.assertEqual(self.codes("paper1/body.tex:2-2"), ["proof-heading"])
        self.assertNotIn("paper1/inactive.tex", self.template()["sources"])

    def test_mathematical_exceptions_and_open_environments(self):
        self.body.write_text(r"$\Z_{\ge 0}, 11/n, \frac{1}{n+1}, 2^{-n}$\begin{proof}")
        self.assertEqual(self.codes(), ["open-environment"])
        self.body.write_text(r"\overline{z}")
        record = self.complete_fixture()
        candidate = next(iter(record["candidates"].values()))
        self.assertFalse(wc.problems(self.template(), record))
        for update in ({"status": "checked"}, {"status": "exception", "evidence": "TODO"}):
            candidate.update(update)
            self.assertTrue(wc.problems(self.template(), record))

    def test_unresolved_dynamic_external_and_cyclic_inputs(self):
        for body in (r"\input{absent}", r"\input\macro", r"\input{\macro{x}}", r"\input{../../other}"):
            self.body.write_text(body)
            self.assertTrue(self.template()["unresolved"])
            self.assertIn("unresolved manuscript inputs", wc.problems(self.template(), self.complete_fixture()))
        self.body.write_text(r"\input{main}")
        with self.assertRaisesRegex(ValueError, "cyclic"):
            self.template()

    def test_metric_hyphens_are_candidates_in_both_languages(self):
        self.body.write_text(r"""$p$-開球 and \(d_X\)-open ball. % $d$-ignored
\verb|$d$-ignored| \iffalse $p$-無効\fi
$d$ に関する開球 and $d(x,y)-1$ and $x$-1.
$\rho$-有界 and $G$-delta.""")
        for language in ("en", "ja"):
            self.options.write_text(f"language: {language}\n")
            hits = self.template()["candidates"]
            self.assertCountEqual([v["match"] for v in hits.values()],
                                  [r"$p$-開球", r"\(d_X\)-open", r"$\rho$-有界", "$G$-delta"])
            self.assertTrue(all(k.startswith("metric-hyphen@") for k in hits))
            self.assertEqual(len(self.template("paper1/body.tex:4-4")["candidates"]), 2)
            self.assertEqual(self.template("paper1/body.tex:2-3")["candidates"], {})

    def test_metric_hyphen_pairs_delimiters_before_matching(self):
        self.body.write_text(r"""$x$ 上での $-\log x$ と $a$ and $-b$. \$5 and $1$-Lipschitz.
$1/2$-Lipschitz, $\varepsilon$-ネット, $\epsilon$-separated, $\rho$-length.
$$x$$-display \[x\]-display \(x\) and \(-y\) and \(\delta_A\)-直径.
$\CustomDistance{X}$-open ball, $d_{\$}$-bounded.
$x
+y$ and $-\infty$ and $p$-開球.""")
        hits = self.template()["candidates"]
        self.assertCountEqual([v["match"] for k, v in hits.items() if k.startswith("metric-hyphen@")],
                              [r"$\rho$-length", r"\(\delta_A\)-直径", r"$\CustomDistance{X}$-open",
                               r"$d_{\$}$-bounded", "$p$-開球"])
        self.assertEqual(len(self.template("paper1/body.tex:6-6")["candidates"]), 1)

    def test_evidence_requires_more_than_a_list_of_locators_or_a_status(self):
        self.body.write_text("Before\nHere\nAfter\n")
        anchor = "paper1/body.tex:1"
        record = self.complete_fixture()
        for text in (anchor + " paper1/body.tex:2", anchor + "、paper1/body.tex:3:4。",
                     anchor + " 確認しました。", anchor + " checked", anchor + " 問題なし",
                     anchor + " and paper1/body.tex:2", anchor + "とpaper1/body.tex:2",
                     anchor + " checked. No issues.", anchor + " 確認済み、問題なし。"):
            record["checks"]["style.sample"]["evidence"] = text
            self.assertTrue(wc.problems(self.template(), record), text)
        record["checks"]["style.sample"]["evidence"] = anchor + " 導入と次段の主語を照合した"
        self.assertEqual(wc.problems(self.template(), record), [])
        record["checks"]["style.sample"].update(status="n/a", evidence="対象外")
        self.assertTrue(wc.problems(self.template(), record))

    def test_finder_metadata_does_not_expire_a_check_but_rule_changes_do(self):
        record = self.complete_fixture()
        ref = self.skills / wc.ROUTES["en"][0] / "references"
        for payload in (b"finder", b"changed view"):
            (ref / ".DS_Store").write_bytes(payload)
            self.assertFalse(wc.problems(self.template(), record))
        (ref / "other.md").write_text("Additional guidance.")
        self.assertTrue(wc.problems(self.template(), record))

    def test_selection_and_anchored_evidence(self):
        focus = "paper1/body.tex:1-1"
        expected = self.template(focus)
        record = self.complete_fixture(focus)
        self.assertFalse(wc.problems(expected, record))
        self.assertTrue(wc.problems(self.template(), record))
        self.receipt.write_text(json.dumps(record))
        self.assertEqual(self.lint(True), ["error"])
        with self.assertRaises(ValueError):
            wc.check(self.root, "paper1", self.receipt, [focus])
        for text in ("checked", "paper1/body.tex:1", "paper1/body.tex:2 outside",
                     "paper1/main.tex:1 elsewhere", "paper1/body.tex:10 outside"):
            record["checks"]["scope.local"]["evidence"] = text
            self.assertTrue(wc.problems(expected, record))
        for target in ("paper1/body.tex:0-1", "paper1/body.tex:1-3", "unknown.tex"):
            with self.assertRaises(ValueError):
                self.template(target)

    def test_reject_incomplete_or_relabelled_checks(self):
        expected = self.template()
        self.assertTrue(wc.problems(expected, expected))
        for key, change in (("scope.local", {"status": "exception"}),
                            ("regression.uses", {"status": "n/a"}),
                            ("style.sample", {"rule": "substitute"}),
                            ("proof.sample", {"status": "pending"})):
            record = self.complete_fixture()
            record["checks"][key].update(change)
            self.assertTrue(wc.problems(expected, record))
        record = self.complete_fixture()
        record["checks"].pop("sources.sample")
        self.assertTrue(wc.problems(expected, record))
        self.receipt.write_text('{"date": "one", "date": "two"}')
        with self.assertRaisesRegex(ValueError, "duplicate"):
            wc.check(self.root, "paper1")

    def test_scope_tracks_configuration_profile_bibliography_and_sibling_skills(self):
        (self.root / "docs").mkdir()
        profile = self.root / "personal.md"
        profile.write_text("Private test profile")
        os.environ["MATH_WRITING_PROFILE"] = str(profile)
        extra = self.root / "diagram.svg"
        extra.write_text("fixture")
        self.options.write_text("writing_files: [diagram.svg]\n")
        for path in [profile, extra, self.root / "docs/STYLE.local.md", self.paper / "STYLE.md",
                     self.paper / "AUTHOR-PROOF-DECISIONS.md", self.paper / "refs.bib",
                     self.skills / wc.ROUTES["en"][0] / "SKILL.md",
                     self.skills / wc.ROUTES["en"][1] / "SKILL.md"]:
            previous = self.template()
            self.assertNotIn(str(self.root), json.dumps(previous))
            self.assertNotIn("Private test profile", json.dumps(previous))
            path.write_text("Revised fixture")
            self.assertNotEqual(previous["inputs_sha256"], self.template()["inputs_sha256"])

    def test_bad_policies_and_rule_lists_fail_closed(self):
        for value in ("language: de", "language: ja\nlanguage: en", "example_vocabulary: 1",
                      "extra: true", "writing_files: [../outside.md]"):
            self.options.write_text(value)
            with self.assertRaises(ValueError):
                self.template()
        self.options.write_text("language: en\n")
        rules = self.skills / wc.ROUTES["en"][0] / "references/mandatory-rules.md"
        rules.write_text("- **scope.local** One\n- **scope.local** Two\n")
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.template()
        os.environ["MATH_WRITING_SKILLS"] = str(self.root / "absent")
        with self.assertRaisesRegex(ValueError, "install"):
            self.template()

    def test_read_only_cli_and_changed_inputs(self):
        args = ["--root", str(self.root), "--paper", "paper1"]
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(wc.main(args + ["--template"]), 0)
        self.assertEqual(json.loads(out.getvalue())["scope"], "whole")
        self.assertFalse(self.receipt.exists())
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(wc.main(args + ["--check"]), 1)
            self.assertEqual(wc.main(args + ["--focus", "absent.tex"]), 2)
        with patch.object(wc, "build_template", side_effect=[{"v": 1}, {"v": 2}]):
            with self.assertRaisesRegex(ValueError, "changed"):
                self.template()
