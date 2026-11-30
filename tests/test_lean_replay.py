import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

from tools.lean_bootstrap import prepare_project
from tools.research_lint import lint_formalization_manifests


TOOLCHAIN = "leanprover/lean4:v4.32.1"


class LeanReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not all(shutil.which(tool) for tool in ("elan", "lake", "lean")):
            raise unittest.SkipTest("requires a locally installed Lean toolchain")
        installed = subprocess.run(["elan", "toolchain", "list"], text=True, capture_output=True)
        if TOOLCHAIN not in {line.split()[0] for line in installed.stdout.splitlines() if line.strip()}:
            raise unittest.SkipTest(f"offline test requires {TOOLCHAIN}")

    def make_project(self, path, name):
        path.mkdir(parents=True)
        (path / "lean-toolchain").write_text(TOOLCHAIN + "\n")
        (path / "lakefile.toml").write_text(f'name = "{name}"\nversion = "0.1.0"\n')

    def test_cold_fetch_replays_a_manifest_after_its_branch_advances(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            dependency, seed, cold = (root / name for name in ("dependency", "seed", "cold"))
            self.make_project(dependency, "dep")
            self.make_project(seed, "sample")

            def git(*args):
                return subprocess.check_output(
                    ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                     "-c", "commit.gpgsign=false", *args], cwd=dependency, text=True,
                ).strip()

            git("init", "-q", "-b", "main")
            git("add", ".")
            git("commit", "-qm", "Initial fixture")
            expected = git("rev-parse", "HEAD")
            with (seed / "lakefile.toml").open("a") as stream:
                stream.write(f'[[require]]\nname = "dep"\ngit = "{dependency.as_uri()}"\nrev = "main"\n')
            subprocess.run(["lake", "update"], cwd=seed, check=True, capture_output=True)
            cold.mkdir()
            for name in ("lake-manifest.json", "lakefile.toml", "lean-toolchain"):
                shutil.copyfile(seed / name, cold / name)
            (dependency / "change").write_text("later revision\n")
            git("add", "change")
            git("commit", "-qm", "Advance fixture")
            lock = cold / "lake-manifest.json"
            before = lock.read_bytes()
            self.assertEqual(json.loads(before)["packages"][0]["rev"], expected)
            for _ in range(2):
                prepare_project(cold, root / "cache", fetch=True)
                self.assertEqual(lock.read_bytes(), before)
                actual = subprocess.check_output(["git", "rev-parse", "HEAD"],
                                                 cwd=cold / ".lake/packages/dep", text=True)
                self.assertEqual(actual.strip(), expected)

    def test_strict_checks_the_qualified_name_in_the_declaring_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            project = root / "formalizations/demo/proof"
            self.make_project(project, "sample")
            result = {"declaration": "Original.bound", "file": "Result.lean",
                      "sorry_count": 0, "axioms": []}
            manifest = {"version": "v0.4", "project": {"name": "sample"},
                        "status": {"sorry_count": 0, "main_results": [result]}}
            (project / "formalization.yaml").write_text(yaml.safe_dump(manifest))
            for source, declaration, expected in [
                ("theorem Original.bound : True := True.intro", "Original.bound", True),
                ("namespace Renamed\ntheorem bound : True := True.intro\nend Renamed", "Original.bound", False),
                ("theorem Original.bound : True := True.intro", "True.intro", False),
            ]:
                with self.subTest(source=source, declaration=declaration):
                    result["declaration"] = declaration
                    (project / "formalization.yaml").write_text(yaml.safe_dump(manifest))
                    (project / "Result.lean").write_text(source + "\n")
                    issues = []
                    projects = lint_formalization_manifests(root, issues, strict=True)
                    self.assertEqual(declaration in projects[project], expected)
                    self.assertEqual(not issues, expected)
            self.assertFalse((project / "lake-manifest.json").exists())
