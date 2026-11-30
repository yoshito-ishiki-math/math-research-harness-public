from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from tools.create_briefing import build_briefing
from tools.new_thread import create_thread
from tools.research_lint import lint_repository
from tools.status import collect_status


class ResearchToolsTests(unittest.TestCase):
    def make_root(self, temporary_raw: str) -> Path:
        root = Path(temporary_raw)
        (root / "threads").mkdir()
        (root / "threads" / "INDEX.md").write_text(
            "# Research threads\n\n"
            "| Thread | Status | Present focus |\n"
            "|---|---|---|\n",
            encoding="utf-8",
        )
        (root / "docs").mkdir()
        (root / "docs" / "PROJECT-FOUNDATIONS.md").write_text(
            "# Foundations\n\nNo admitted facts.\n", encoding="utf-8"
        )
        (root / "STEERING.md").write_text(
            "# Steering\n\nNo cross-thread direction.\n", encoding="utf-8"
        )
        return root

    def make_formal_project(
        self,
        root: Path,
        declaration: str = "Test.formalTheorem",
    ) -> Path:
        project = root / "formalizations" / "test-thread" / "test-proof"
        project.mkdir(parents=True)
        (project / "lean-toolchain").write_text(
            "leanprover/lean4:v4.32.1\n", encoding="utf-8"
        )
        (project / "lakefile.toml").write_text(
            'name = "test-proof"\nversion = "0.1.0"\n', encoding="utf-8"
        )
        final_name = declaration.rsplit(".", 1)[-1]
        (project / "Solution.lean").write_text(
            f"namespace Test\n\ntheorem {final_name} : True := by trivial\n\nend Test\n",
            encoding="utf-8",
        )
        (project / "formalization.yaml").write_text(
            'version: "v0.4"\n'
            "project:\n"
            '  name: "Test proof"\n'
            "status:\n"
            "  sorry_count: 0\n"
            "  main_results:\n"
            f'    - declaration: "{declaration}"\n'
            '      file: "Solution.lean"\n'
            "      sorry_count: 0\n"
            "      axioms: []\n",
            encoding="utf-8",
        )
        return project

    def test_new_thread_creates_lint_clean_records(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_raw:
            root = self.make_root(temporary_raw)
            created = create_thread(
                root,
                "test-thread",
                "Test thread",
                "Test the first boundary",
                "active",
                "none",
                "test-agent",
            )
            self.assertEqual(len(created), 3)
            self.assertTrue(all(path.exists() for path in created))
            self.assertEqual(lint_repository(root), [])

            rows = collect_status(root)
            self.assertEqual(rows[0]["thread"], "test-thread")
            self.assertEqual(rows[0]["claims"], 0)

    def test_lint_detects_unknown_and_unsound_dependencies(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_raw:
            root = self.make_root(temporary_raw)
            create_thread(
                root,
                "test-thread",
                "Test thread",
                "Test dependencies",
                "active",
                "none",
                "test-agent",
            )
            claims = root / "threads" / "test-thread" / "CLAIMS.md"
            claims.write_text(
                "# Durable claims: test thread\n\n"
                "### C0 — Open dependency\n\n"
                "Status: open\n\n"
                "Statement: The supporting statement holds.\n\n"
                "Dependencies: none\n\n"
                "### C1 — Unsupported theorem\n\n"
                "Status: proved/agent\n\n"
                "Statement: The test conclusion holds.\n\n"
                "Evidence:\n"
                "- [`proof.md`](notes/proof.md)\n\n"
                "Dependencies: `test-thread:C0`, `test-thread:UNKNOWN`\n",
                encoding="utf-8",
            )
            (claims.parent / "notes" / "proof.md").write_text(
                "# Proof\n", encoding="utf-8"
            )
            codes = {issue.code for issue in lint_repository(root)}
            self.assertIn("claim.unknown-dependency", codes)
            self.assertIn("claim.unsound-dependency", codes)

    def test_lint_requires_complete_formal_verification_record(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_raw:
            root = self.make_root(temporary_raw)
            create_thread(
                root,
                "test-thread",
                "Test thread",
                "Test formal verification records",
                "active",
                "none",
                "test-agent",
            )
            claims = root / "threads" / "test-thread" / "CLAIMS.md"
            formal_record = claims.parent / "notes" / "formal-proof.md"
            claims.write_text(
                "# Durable claims: test thread\n\n"
                "### C1 — Formally verified theorem\n\n"
                "Status: verified-formally\n\n"
                "Work state: none\n\n"
                "Statement: The fixed formal theorem matches the intended claim.\n\n"
                "Evidence:\n"
                "- [`formal-proof.md`](notes/formal-proof.md)\n\n"
                "Dependencies: none\n",
                encoding="utf-8",
            )
            formal_record.write_text("# Formal verification\n", encoding="utf-8")
            codes = {issue.code for issue in lint_repository(root)}
            self.assertIn("claim.incomplete-formal-record", codes)

            self.make_formal_project(root)
            formal_record.write_text(
                "# Formal verification\n\n"
                "Formal project: [test-proof](../../../formalizations/test-thread/test-proof/)\n\n"
                "## Formal statement\n\nExact theorem declaration.\n\n"
                "Theorem: `Test.formalTheorem`\n\n"
                "## Informal alignment\n\nVerdict: pass\n\n"
                "## Verification\n\nThe project builds.\n\n"
                "## Trust boundary\n\nAxiom audit recorded.\n\n"
                "## Reproduction\n\nExact commands recorded.\n",
                encoding="utf-8",
            )
            codes = {issue.code for issue in lint_repository(root)}
            self.assertNotIn("claim.incomplete-formal-record", codes)

    def test_lint_accepts_generated_formalization_progress(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_raw:
            root = self.make_root(temporary_raw)
            project = self.make_formal_project(root)
            (project / "PROGRESS.md").write_text(
                "# Lean progress: Test proof\n\n"
                "Updated: 2026-08-30 12:34:56 +0900\n\n"
                "Project state: formalization-in-progress\n\n"
                "Canonical target: `test-thread:C1`\n\n"
                "## Current target\n\nTarget.\n\n"
                "## Established in Lean\n\n- Result.\n\n"
                "## Current obstruction\n\nnone\n\n"
                "## Next action\n\nReview.\n\n"
                "## Informal alignment\n\nStatus: pending\n\n"
                "## Automated snapshot\n\n"
                "<!-- lean-progress:auto:start -->\n\n"
                "- Placeholders detected: 0\n\n"
                "<!-- lean-progress:auto:end -->\n",
                encoding="utf-8",
            )
            codes = {issue.code for issue in lint_repository(root)}
            self.assertFalse(any(code.startswith("formal-progress.") for code in codes))

    def test_lint_rejects_malformed_formalization_progress(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_raw:
            root = self.make_root(temporary_raw)
            project = self.make_formal_project(root)
            (project / "PROGRESS.md").write_text(
                "# Lean progress\n\n"
                "Updated: later\n\n"
                "Project state: complete\n\n"
                "Canonical target: `<thread>:<claim-id>`\n\n"
                "<!-- lean-progress:auto:start -->\n",
                encoding="utf-8",
            )
            codes = {issue.code for issue in lint_repository(root)}
            self.assertIn("formal-progress.missing-heading", codes)
            self.assertIn("formal-progress.invalid-auto-block", codes)
            self.assertIn("formal-progress.invalid-updated", codes)
            self.assertIn("formal-progress.invalid-state", codes)
            self.assertIn("formal-progress.invalid-target", codes)
            self.assertIn("formal-progress.missing-snapshot", codes)

    def test_proved_claim_may_depend_on_formally_verified_claim(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_raw:
            root = self.make_root(temporary_raw)
            create_thread(
                root,
                "test-thread",
                "Test thread",
                "Test formal dependencies",
                "active",
                "none",
                "test-agent",
            )
            claims = root / "threads" / "test-thread" / "CLAIMS.md"
            notes = claims.parent / "notes"
            self.make_formal_project(root)
            (notes / "formal-proof.md").write_text(
                "# Formal verification\n\n"
                "Formal project: [test-proof](../../../formalizations/test-thread/test-proof/)\n\n"
                "## Formal statement\n\nExact theorem declaration.\n\n"
                "Theorem: `Test.formalTheorem`\n\n"
                "## Informal alignment\n\nVerdict: pass\n\n"
                "## Verification\n\nThe project builds.\n\n"
                "## Trust boundary\n\nAxiom audit recorded.\n\n"
                "## Reproduction\n\nExact commands recorded.\n",
                encoding="utf-8",
            )
            (notes / "paper-proof.md").write_text("# Proof\n", encoding="utf-8")
            claims.write_text(
                "# Durable claims: test thread\n\n"
                "### C0 — Formal dependency\n\n"
                "Status: verified-formally\n\n"
                "Statement: The formal supporting statement holds.\n\n"
                "Evidence:\n- [`formal-proof.md`](notes/formal-proof.md)\n\n"
                "Dependencies: none\n\n"
                "### C1 — Derived theorem\n\n"
                "Status: proved/agent\n\n"
                "Statement: The derived conclusion holds.\n\n"
                "Evidence:\n- [`paper-proof.md`](notes/paper-proof.md)\n\n"
                "Dependencies: `test-thread:C0`\n",
                encoding="utf-8",
            )
            codes = {issue.code for issue in lint_repository(root)}
            self.assertNotIn("claim.unsound-dependency", codes)

    def test_lint_detects_formal_manifest_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_raw:
            root = self.make_root(temporary_raw)
            create_thread(
                root,
                "test-thread",
                "Test thread",
                "Test formal manifest mismatch",
                "active",
                "none",
                "test-agent",
            )
            project = self.make_formal_project(root, "Test.actualTheorem")
            claims = root / "threads" / "test-thread" / "CLAIMS.md"
            record = claims.parent / "notes" / "formal-proof.md"
            claims.write_text(
                "# Durable claims: test thread\n\n"
                "### C1 — Mismatched formal theorem\n\n"
                "Status: verified-formally\n\n"
                "Statement: The intended statement holds.\n\n"
                "Evidence:\n- [`formal-proof.md`](notes/formal-proof.md)\n\n"
                "Dependencies: none\n",
                encoding="utf-8",
            )
            record.write_text(
                "# Formal verification\n\n"
                "Formal project: [test-proof](../../../formalizations/test-thread/test-proof/)\n\n"
                "## Formal statement\n\n"
                "Theorem: `Test.differentTheorem`\n\n"
                "## Informal alignment\n\nVerdict: pass\n\n"
                "## Verification\n\nPassed.\n\n"
                "## Trust boundary\n\nRecorded.\n\n"
                "## Reproduction\n\nRecorded.\n",
                encoding="utf-8",
            )
            codes = {issue.code for issue in lint_repository(root)}
            self.assertIn("claim.incomplete-formal-record", codes)

            (project / "Solution.lean").write_text(
                "-- theorem actualTheorem : True := by trivial\n",
                encoding="utf-8",
            )
            codes = {issue.code for issue in lint_repository(root)}
            self.assertIn("formalization.declaration-not-in-source", codes)

    def test_lint_rejects_unreproducible_formal_project(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_raw:
            root = self.make_root(temporary_raw)
            project = root / "formalizations" / "test-thread" / "broken-proof"
            project.mkdir(parents=True)
            (project / "lean-toolchain").write_text("stable\n", encoding="utf-8")
            (project / "formalization.yaml").write_text(
                'version: "v0.4"\n'
                "status:\n"
                "  sorry_count: 1\n"
                "  main_results:\n"
                '    - declaration: "Test.missingTheorem"\n'
                '      file: "Missing.lean"\n'
                "      sorry_count: 1\n"
                "      axioms: not-a-list\n",
                encoding="utf-8",
            )
            codes = {issue.code for issue in lint_repository(root)}
            self.assertTrue(
                {
                    "formalization.unpinned-toolchain",
                    "formalization.missing-lakefile",
                    "formalization.nonzero-project-sorry-count",
                    "formalization.nonzero-sorry-count",
                    "formalization.invalid-axioms",
                    "formalization.missing-source",
                }.issubset(codes)
            )

    def test_lint_checks_paper_claim_status(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_raw:
            root = self.make_root(temporary_raw)
            create_thread(
                root,
                "test-thread",
                "Test thread",
                "Test paper mapping",
                "active",
                "none",
                "test-agent",
            )
            claims = root / "threads" / "test-thread" / "CLAIMS.md"
            claims.write_text(
                "# Durable claims: test thread\n\n"
                "### C1 — Open statement\n\n"
                "Status: open\n\n"
                "Statement: The test question has a positive answer.\n\n"
                "Dependencies: none\n",
                encoding="utf-8",
            )
            paper = root / "paper2"
            paper.mkdir()
            (paper / "CLAIMS.md").write_text(
                "# Paper claim map\n\n"
                "### thm:test — Test theorem\n\n"
                "Canonical claim: test-thread:C1\n\n"
                "Evidence status: proved/agent\n\n"
                "Last checked: 2026-08-01\n",
                encoding="utf-8",
            )
            codes = {issue.code for issue in lint_repository(root)}
            self.assertIn("paper.status-mismatch", codes)

    def test_lint_rejects_legacy_and_zero_padded_paper_directories(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_raw:
            root = self.make_root(temporary_raw)
            (root / "paper").mkdir()
            (root / "paper01").mkdir()
            issues = lint_repository(root)
            invalid_paths = {
                issue.path
                for issue in issues
                if issue.code == "paper.invalid-directory-name"
            }
            self.assertEqual(invalid_paths, {"paper", "paper01"})

    def test_lint_requires_claim_map_in_each_numbered_paper(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_raw:
            root = self.make_root(temporary_raw)
            (root / "paper3").mkdir()
            codes = {issue.code for issue in lint_repository(root)}
            self.assertIn("paper.missing-claim-map", codes)

    def test_lint_requires_numbered_papers_in_paper_index(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_raw:
            root = self.make_root(temporary_raw)
            paper = root / "paper4"
            paper.mkdir()
            (paper / "CLAIMS.md").write_text("# Paper claim map\n", encoding="utf-8")
            codes = {issue.code for issue in lint_repository(root)}
            self.assertIn("paper.missing-index", codes)

            (root / "PAPERS.md").write_text("# Paper index\n", encoding="utf-8")
            codes = {issue.code for issue in lint_repository(root)}
            self.assertIn("paper.unindexed-directory", codes)

            (paper / "README.md").write_text("# Paper 4\n", encoding="utf-8")
            (root / "PAPERS.md").write_text(
                "# Paper index\n\n[paper4](paper4/README.md)\n",
                encoding="utf-8",
            )
            codes = {issue.code for issue in lint_repository(root)}
            self.assertNotIn("paper.missing-index", codes)
            self.assertNotIn("paper.unindexed-directory", codes)

    def test_briefing_contains_canonical_sources(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_raw:
            root = self.make_root(temporary_raw)
            create_thread(
                root,
                "test-thread",
                "Test thread",
                "Test briefing",
                "active",
                "none",
                "test-agent",
            )
            briefing = build_briefing(
                root,
                "test-thread",
                "Determine the exact boundary.",
                "Reviewer A",
                include_foundations=True,
            )
            self.assertIn("Determine the exact boundary.", briefing)
            self.assertIn("No admitted facts.", briefing)
            self.assertIn("No mathematical results have been established", briefing)
            self.assertIn("Do not change owner direction", briefing)

    def test_briefing_uses_only_applicable_sources(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = self.make_root(directory)
            create_thread(root, "sample", "Sample", "Study", "active", "none", "test")
            thread = root / "threads/sample"
            ledger = thread / "LEDGER.md"
            catalog = thread / "RESULTS.md"
            (thread / "CLAIMS.md").rename(catalog)
            ledger.write_text(ledger.read_text().replace("CLAIMS.md", "RESULTS.md"))
            foundations = root / "docs/PROJECT-FOUNDATIONS.md"
            foundations.unlink()
            report = build_briefing(root, "sample", "Question", "Reader")
            sources = next(line for line in report.splitlines() if line.startswith("Prepared from:"))
            self.assertIn("threads/sample/RESULTS.md", sources)
            self.assertNotIn("CLAIMS.md", sources)
            self.assertNotIn("PROJECT-FOUNDATIONS", report)
            foundations.write_text("# Foundations\n\nApplicable convention.\n")
            ledger.write_text(ledger.read_text() + "\nSee [foundations](../../docs/PROJECT-FOUNDATIONS.md).\n")
            self.assertIn("Applicable convention.", build_briefing(root, "sample", "Question", "Reader"))

    def test_formal_declarations_keep_their_namespace(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = self.make_root(directory)
            project = self.make_formal_project(root)
            source = project / "Solution.lean"
            source.write_text("theorem Test.formalTheorem : True := True.intro\n")
            code = "formalization.declaration-not-in-source"
            self.assertNotIn(code, {i.code for i in lint_repository(root)})
            source.write_text("namespace Wrong\ntheorem formalTheorem : True := True.intro\nend Wrong\n")
            self.assertIn(code, {i.code for i in lint_repository(root)})

    def test_ignored_scratch_links_do_not_block_formal_records(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = self.make_root(directory)
            scratch = root / ".research-scratch/sample/work/draft.md"
            scratch.parent.mkdir(parents=True)
            scratch.write_text("[Next step](missing.md)\n")
            self.assertNotIn("markdown.broken-link", {i.code for i in lint_repository(root)})
            (root / "STEERING.md").write_text("[Actual missing source](missing.md)\n")
            self.assertIn("markdown.broken-link", {i.code for i in lint_repository(root)})


if __name__ == "__main__":
    unittest.main()
