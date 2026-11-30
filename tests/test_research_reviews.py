from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

import yaml

from tools.new_thread import create_thread
from tools.research_lint import lint_dependency_cycles, lint_repository, main as lint_main
from tools.research_records import Claim, parse_claims, parse_paper_claims
from tools.review_snapshot import (
    build_snapshot, main as snapshot_main, manuscript_files, record_problems,
)


class ReviewChecksTests(unittest.TestCase):
    """One offline suite for migration, cycles, and review-input regressions."""

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        (self.root / "threads").mkdir()
        (self.root / "threads/INDEX.md").write_text(
            "# Threads\n\n| Thread | Status | Focus |\n|---|---|---|\n"
        )
        create_thread(self.root, "demo", "Demo", "Tests", "active", "none", "test")
        self.catalog = self.root / "threads/demo/CLAIMS.md"
        self.catalog.write_text(
            "# Claims\n\n### A — Supporting fact\n\nStatus: proved/agent\n\n"
            "Statement: A holds.\n\nEvidence:\n- [Proof](notes/proof.md)\n\n"
            "Dependencies: none\n\n### B — Main fact\n\nStatus: proved/owner-checked\n\n"
            "Statement: B holds.\n\nEvidence:\n- [Proof](notes/proof.md)\n\n"
            "Dependencies: demo:A\n"
        )
        self.proof = self.root / "threads/demo/notes/proof.md"
        self.proof.write_text("# Fictional test evidence\n")
        self.paper = self.root / "paper1"
        (self.paper / "reviews").mkdir(parents=True)
        (self.paper / "main.tex").write_text(r"\begin{theorem}\label{thm:test}B holds.\end{theorem}")
        (self.paper / "README.md").write_text("# Paper\n")
        (self.root / "PAPERS.md").write_text("# Papers\n\n[paper1](paper1/README.md)\n")
        self.mapping = self.paper / "CLAIMS.md"
        self.mapping.write_text(
            "# Mapping\n\n### thm:test — Main theorem\n\nCanonical claim: demo:B\n\n"
            "Evidence status: proved/owner-checked\n\nLast checked: 2026-09-11\n"
        )

    def claims(self) -> dict[str, Claim]:
        return {claim.key: claim for claim in parse_claims(self.catalog, "demo")}

    def test_published_snapshot_example_uses_the_numeric_coordinate(self) -> None:
        public_root = Path(__file__).resolve().parents[1]
        with contextlib.redirect_stdout(io.StringIO()) as output:
            code = snapshot_main(["--root", str(public_root), "--kind", "proof",
                                  "--paper", "paper1", "--claim", "sample-inquiry:1"])
        self.assertEqual(code, 0)
        self.assertEqual(set(yaml.safe_load(output.getvalue())["claims"]), {"sample-inquiry:1"})

    def test_statement_digest_includes_math_lists_and_fenced_math(self) -> None:
        original = self.catalog.read_text().replace(
            "Statement: A holds.", "Statement: Suppose A holds.\n\n- First condition.\n\n"
            "$$x \\le 1.$$\n\n~~~math\ny = 2\n~~~"
        )
        self.catalog.write_text(original)
        self.install_reviews()
        reviewed = self.catalog.read_text()
        for old, new in [("First condition", "Second condition"), ("le 1", "le 3"), ("y = 2", "y = 4")]:
            with self.subTest(old=old):
                self.catalog.write_text(reviewed.replace(old, new))
                self.assertIn("paper.proof-review", {i.code for i in lint_repository(self.root, strict=True)})

    def test_strict_coverage_follows_the_manuscript_in_both_directions(self) -> None:
        self.install_reviews()
        (self.paper / "sections").mkdir()
        (self.paper / "main.tex").write_text(
            "\\newtheorem{result}{Theorem}\n\\begin{document}\n\\input{sections/results}\n\\end{document}\n"
        )
        current = self.paper / "sections/results.tex"
        current.write_text(
            "% \\begin{theorem}\\label{comment}\\end{theorem}\n"
            "\\iffalse\\begin{lemma}\\label{inactive}\\end{lemma}\\fi\n"
            "\\begin{result}\\label{thm:new}An assertion.\\end{result}\n"
            "\\begin{verbatim}\\begin{lemma}\\label{example}\\end{lemma}\\end{verbatim}\n"
        )
        (self.paper / "unused.tex").write_text(r"\begin{lemma}\label{thm:test}\end{lemma}")
        coverage = [i.message for i in lint_repository(self.root, strict=True)
                    if i.code == "paper.claim-label-coverage"]
        self.assertEqual(len(coverage), 2)
        self.assertTrue(any("thm:new" in message for message in coverage))
        self.assertTrue(any("thm:test" in message for message in coverage))
        current.write_text(current.read_text().replace("thm:new", "thm:test"))
        self.assertNotIn("paper.claim-label-coverage", {i.code for i in lint_repository(self.root, strict=True)})
        with current.open("a") as stream:
            stream.write(r"\begin{theorem}\label{thm:test}Second theorem.\end{theorem}")
        self.assertTrue(any("duplicate statement label" in i.message
                            for i in lint_repository(self.root, strict=True)))

    def install_reviews(self) -> None:
        self.catalog.write_text(self.catalog.read_text() +
                                "\nOwner check: [Confirmation](notes/owner.yaml)\n")
        self.mapping.write_text(self.mapping.read_text() +
                                "\nProof review: [Audit](reviews/proof.yaml)\n\n"
                                "Writing review: [Review](reviews/writing.yaml)\n")
        for kind in ("owner", "proof", "writing"):
            path = (self.proof.parent / "owner.yaml" if kind == "owner"
                    else self.paper / f"reviews/{kind}.yaml")
            record = build_snapshot(self.root, self.claims(), ["demo:B"], kind,
                                    None if kind == "owner" else "paper1")
            record.update(date="2026-09-11", reviewer="Fictional test reviewer", verdict="pass",
                          provenance="proof.md" if kind == "owner"
                          else "../../threads/demo/notes/proof.md")
            path.write_text(yaml.safe_dump(record))

    def test_migration_severity_exit_status_and_no_status_mutation(self) -> None:
        before = self.catalog.read_bytes()
        issues = lint_repository(self.root)
        self.assertEqual({i.code for i in issues},
                         {"claim.owner-check", "paper.proof-review", "paper.writing-review"})
        self.assertTrue(all(i.severity == "warning" for i in issues))
        for strict, exit_code, status in [(False, 0, "warning"), (True, 1, "error")]:
            with self.subTest(strict=strict), contextlib.redirect_stdout(io.StringIO()) as output:
                args = ["--root", str(self.root), "--json"] + (["--strict"] if strict else [])
                self.assertEqual(lint_main(args), exit_code)
                payload = json.loads(output.getvalue())
                self.assertEqual(payload["status"], status)
                self.assertEqual({i["severity"] for i in payload["issues"]},
                                 {"error" if strict else "warning"})
        self.assertEqual(before, self.catalog.read_bytes())

    def test_current_records_pass_and_stale_inputs_require_review(self) -> None:
        self.install_reviews()
        self.assertEqual(lint_repository(self.root, strict=True), [])
        mutations = [
            (self.catalog, self.catalog.read_text().replace("A holds.", "A holds under H."),
             {"claim.owner-check", "paper.proof-review", "paper.writing-review"}),
            (self.catalog, self.catalog.read_text().replace("Dependencies: demo:A", "Dependencies: none"),
             {"claim.owner-check", "paper.proof-review", "paper.writing-review"}),
            (self.proof, "# Changed proof\n", {"claim.owner-check", "paper.proof-review", "paper.writing-review"}),
            (self.paper / "main.tex", "Changed theorem", {"paper.proof-review", "paper.writing-review"}),
            (self.paper / "new.tex", "Additional source", {"paper.proof-review", "paper.writing-review"}),
            (self.paper / "new.bib", "New citation data", {"paper.proof-review", "paper.writing-review"}),
            (self.paper / "main.tex", None, {"paper.proof-review", "paper.writing-review"}),
        ]
        for path, content, expected in mutations:
            with self.subTest(path=path.name, content=content):
                before = path.read_bytes() if path.exists() else None
                if content is None:
                    path.unlink()
                else:
                    path.write_text(content)
                issues = lint_repository(self.root)
                self.assertEqual({i.code for i in issues}, expected)
                self.assertTrue(all(i.severity == "warning" for i in issues))
                if before is None:
                    path.unlink()
                else:
                    path.write_bytes(before)

    def test_cycles_cross_threads_diamond_and_long_chain(self) -> None:
        prototype = self.claims()["demo:A"]
        for edges, expected in [
            ({"demo:A": "demo:A"}, "demo:A -> demo:A"),
            ({"demo:A": "other:B", "other:B": "demo:A"}, "demo:A -> other:B -> demo:A"),
            ({"demo:A": "demo:B, demo:C", "demo:B": "demo:D", "demo:C": "demo:D", "demo:D": "none"}, None),
            ({f"demo:C{i}": f"demo:C{i+1}" if i < 1499 else "none" for i in range(1500)}, None),
        ]:
            with self.subTest(expected=expected, size=len(edges)):
                claims = {key: replace(prototype, thread=key.split(":")[0], claim_id=key.split(":")[1],
                                       dependencies_raw=deps) for key, deps in edges.items()}
                issues = []
                lint_dependency_cycles(claims, issues, self.root)
                if expected:
                    self.assertEqual(len(issues), 1)
                    self.assertIn(expected, issues[0].message)
                    self.assertEqual(issues[0].severity, "error")
                else:
                    self.assertEqual(issues, [])
        self.catalog.write_text(self.catalog.read_text().replace("Dependencies: none", "Dependencies: demo:B"))
        self.assertIn("claim.dependency-cycle", {i.code for i in lint_repository(self.root)})

    def test_invalid_records_fail_closed_without_crashing(self) -> None:
        self.install_reviews()
        path = self.paper / "reviews/proof.yaml"
        good = yaml.safe_load(path.read_text())
        changes = [{"date": "2026-02-30"}, {"date": "20260911"}, {"kind": "writing"},
                   {"reviewer": ""}, {"mode": "owner"}, {"verdict": "pending"},
                   {"provenance": "proof.yaml"}, {"provenance": "/etc/passwd"},
                   {"claims": []}, {"extra_files": ["bad"]}, {"version": True}]
        for change in changes:
            with self.subTest(change=change):
                path.write_text(yaml.safe_dump({**good, **change}))
                issues = lint_repository(self.root, strict=True)
                self.assertIn("paper.proof-review", {i.code for i in issues})
                self.assertTrue(all(i.severity == "error" for i in issues))
        for content in ("[invalid: yaml", "- not a mapping", "null"):
            with self.subTest(content=content):
                path.write_text(content)
                self.assertIn("paper.proof-review", {i.code for i in lint_repository(self.root)})

    def test_snapshot_command_only_prints_pending_records(self) -> None:
        before = {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        with contextlib.redirect_stdout(io.StringIO()) as output:
            result = snapshot_main(["--root", str(self.root), "--kind", "proof", "--paper", "paper1",
                                    "--claim", "demo:A", "--claim", "demo:B"])
        self.assertEqual(result, 0)
        record = yaml.safe_load(output.getvalue())
        self.assertEqual(record["verdict"], "pending")
        self.assertIsNone(record["reviewer"])
        self.assertIsNone(record["date"])
        self.assertEqual(set(record["claims"]), {"demo:A", "demo:B"})
        self.assertTrue(record_problems(self.root, self.paper / "pending.yaml", record,
                                        "proof", "demo:B", self.claims(), "paper1"))
        after = {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        self.assertEqual(before, after)

    def test_owner_record_with_paper_scope_checks_that_scope(self) -> None:
        self.install_reviews()
        path = self.proof.parent / "owner.yaml"
        record = build_snapshot(self.root, self.claims(), ["demo:B"], "owner", "paper1")
        record.update(date="2026-09-11", reviewer="Fictional owner", verdict="pass", provenance="proof.md")
        path.write_text(yaml.safe_dump(record))
        self.assertEqual(lint_repository(self.root, strict=True), [])
        (self.paper / "main.tex").write_text("Changed after owner review")
        self.assertIn("claim.owner-check", {i.code for i in lint_repository(self.root)})

    def test_extra_inputs_generated_files_and_symlinks(self) -> None:
        extra = self.root / "diagram.svg"
        extra.write_text("first")
        record = build_snapshot(self.root, self.claims(), ["demo:B"], "proof", "paper1", ["diagram.svg"])
        record.update(date="2026-09-11", reviewer="Test", verdict="pass",
                      provenance="../threads/demo/notes/proof.md")
        record_path = self.paper / "review.yaml"
        self.assertEqual(record_problems(self.root, record_path, record, "proof", "demo:B", self.claims(), "paper1"), [])
        (self.paper / "build").mkdir()
        (self.paper / "build/output.tex").write_text("generated")
        for name in ("archives", "submission"):
            directory = self.paper / name / "source"
            directory.mkdir(parents=True)
            (directory / "main.tex").write_text("Kicho release copy")
        self.assertEqual(record["files"], manuscript_files(self.root, "paper1"))
        extra.write_text("second")
        self.assertIn("extra review input changed: diagram.svg",
                      record_problems(self.root, record_path, record, "proof", "demo:B", self.claims(), "paper1"))
        (self.paper / "outside.tex").symlink_to("/etc/passwd")
        with self.assertRaises(ValueError):
            manuscript_files(self.root, "paper1")
        (self.paper / "outside.tex").unlink()
        (self.paper / "linked-directory").symlink_to(self.root / "threads", target_is_directory=True)
        with self.assertRaises(ValueError):
            manuscript_files(self.root, "paper1")

    def test_documented_examples_are_not_live_records_or_links(self) -> None:
        example = ("\n````markdown\n### fake — Example\n\nCanonical claim: absent:X\n\n"
                   "Proof review: [Missing](missing.yaml)\n```\n````\n"
                   "\n~~~markdown\n### fake2 — Example\n\n[Missing](also-missing.yaml)\n~~~\n")
        self.mapping.write_text(self.mapping.read_text() + example)
        self.catalog.write_text(self.catalog.read_text() + example)
        self.assertEqual(len(parse_paper_claims(self.mapping)), 1)
        self.assertEqual(len(self.claims()), 2)
        self.assertNotIn("markdown.broken-link", {i.code for i in lint_repository(self.root)})


if __name__ == "__main__":
    unittest.main()
