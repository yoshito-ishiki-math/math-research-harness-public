from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from tools.lean_progress import (
    AUTO_END,
    AUTO_START,
    BuildRecord,
    collect_state,
    initial_progress,
    render_snapshot,
    update_progress,
)


class LeanProgressTests(unittest.TestCase):
    def make_project(self, root: Path) -> Path:
        project = root / "formalizations" / "thread" / "proof"
        project.mkdir(parents=True)
        (project / "lean-toolchain").write_text("leanprover/lean4:v4.32.1\n")
        (project / "lakefile.toml").write_text(
            'name = "proof"\nversion = "0.1.0"\n'
        )
        (project / "Solution.lean").write_text(
            "-- theorem ignored : False := by sorry\n"
            "/- lemma hidden : False := by admit -/\n"
            'def message := "sorry"\n'
            "theorem finished : True := by trivial\n"
            "lemma unfinished : True := by sorry\n"
        )
        (project / "formalization.yaml").write_text(
            'version: "v0.4"\n'
            "project:\n"
            '  name: "Test formalization"\n'
            "status:\n"
            "  main_results:\n"
            '    - declaration: "Test.finished"\n'
            '      file: "Solution.lean"\n'
        )
        (project / "lake-manifest.json").write_text(
            json.dumps(
                {
                    "packages": [
                        {
                            "type": "git",
                            "name": "mathlib",
                            "rev": "abc123",
                        }
                    ]
                }
            )
        )
        subprocess.run(["git", "init", "-q"], cwd=root, check=True)
        subprocess.run(
            ["git", "config", "user.email", "lean-progress@example.invalid"],
            cwd=root,
            check=True,
        )
        subprocess.run(
            ["git", "config", "user.name", "Lean Progress Test"],
            cwd=root,
            check=True,
        )
        subprocess.run(["git", "add", "."], cwd=root, check=True)
        subprocess.run(["git", "commit", "-qm", "Initial project"], cwd=root, check=True)
        return project

    def test_collects_sources_declarations_and_real_placeholders(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_raw:
            project = self.make_project(Path(temporary_raw))
            state = collect_state(project)
            source = state.sources[0]
            self.assertEqual(source.path, "Solution.lean")
            self.assertEqual(source.placeholders, 1)
            self.assertEqual(source.declarations, ("message", "finished", "unfinished"))
            self.assertEqual(state.dependencies, ("mathlib@abc123",))
            self.assertEqual(state.git_state, "clean")

    def test_initial_progress_contains_human_and_machine_sections(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_raw:
            project = self.make_project(Path(temporary_raw))
            text = initial_progress(collect_state(project), "thread:C1")
            self.assertIn("Canonical target: `thread:C1`", text)
            self.assertIn("## Current obstruction", text)
            self.assertEqual(text.count(AUTO_START), 1)
            self.assertEqual(text.count(AUTO_END), 1)

    def test_update_preserves_human_sections_and_replaces_snapshot(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_raw:
            project = self.make_project(Path(temporary_raw))
            state = collect_state(project)
            original = initial_progress(state, "thread:C1").replace(
                "Describe the exact declaration and informal statement currently being formalized.",
                "Formalize the exact test theorem.",
            )
            (project / "Extra.lean").write_text("lemma extra : True := by trivial\n")
            updated = update_progress(original, collect_state(project, previous=original))
            self.assertIn("Formalize the exact test theorem.", updated)
            self.assertIn("`Extra.lean`", updated)
            self.assertEqual(updated.count(AUTO_START), 1)
            self.assertEqual(updated.count(AUTO_END), 1)

    def test_snapshot_reports_no_build_without_claiming_failure(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_raw:
            project = self.make_project(Path(temporary_raw))
            snapshot = render_snapshot(collect_state(project))
            self.assertIn("Last recorded build: not recorded", snapshot)

    def test_update_without_build_preserves_last_build_record(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_raw:
            project = self.make_project(Path(temporary_raw))
            build = BuildRecord(
                command="lake build",
                status="fail",
                timestamp="2026-08-30T00:00:00+00:00",
                summary="error: unfinished proof",
                log=".lake/progress/last-build.log",
            )
            initial = initial_progress(
                replace(collect_state(project), build=build),
                "thread:C1",
            )
            refreshed = collect_state(project, previous=initial)
            self.assertEqual(refreshed.build, build)
            self.assertIn("Last recorded build: `fail`", render_snapshot(refreshed))


if __name__ == "__main__":
    unittest.main()
