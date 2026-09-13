from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from tools.lean_bootstrap import (
    BootstrapError,
    find_compatible_entry,
    package_errors,
    prepare_project,
    read_project_spec,
)


class LeanBootstrapTests(unittest.TestCase):
    def make_dependency(self, packages: Path, name: str) -> str:
        repository = packages / name
        repository.mkdir(parents=True)
        subprocess.run(["git", "init", "-q"], cwd=repository, check=True)
        subprocess.run(
            ["git", "config", "user.email", "lean-bootstrap@example.invalid"],
            cwd=repository,
            check=True,
        )
        subprocess.run(
            ["git", "config", "user.name", "Lean Bootstrap Test"],
            cwd=repository,
            check=True,
        )
        (repository / "Source.lean").write_text("theorem test : True := by trivial\n")
        subprocess.run(["git", "add", "Source.lean"], cwd=repository, check=True)
        subprocess.run(["git", "commit", "-qm", "Initial dependency"], cwd=repository, check=True)
        return subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=repository,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()

    def make_project(self, root: Path, name: str, revision: str, with_packages: bool) -> Path:
        project = root / name
        project.mkdir()
        (project / "lean-toolchain").write_text("leanprover/lean4:v4.32.1\n")
        manifest = {
            "version": "1.2.0",
            "packagesDir": ".lake/packages",
            "packages": [
                {
                    "url": "https://example.invalid/mathlib4.git",
                    "type": "git",
                    "subDir": None,
                    "scope": "",
                    "rev": revision,
                    "name": "mathlib",
                },
                {
                    "type": "path",
                    "name": name,
                    "url": "..",
                    "rev": "main",
                },
            ],
            "name": name,
        }
        (project / "lake-manifest.json").write_text(json.dumps(manifest) + "\n")
        if with_packages:
            source = root / "dependency-source" / "mathlib"
            destination = project / ".lake" / "packages" / "mathlib"
            destination.parent.mkdir(parents=True)
            subprocess.run(["cp", "-cR", str(source), str(destination)], check=True)
        return project

    def test_projects_with_different_root_names_share_a_cache_key(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_raw:
            root = Path(temporary_raw)
            revision = self.make_dependency(root / "dependency-source", "mathlib")
            first = self.make_project(root, "first", revision, False)
            second = self.make_project(root, "second", revision, False)
            self.assertEqual(read_project_spec(first).cache_key, read_project_spec(second).cache_key)

    def test_snapshot_restores_an_independent_packages_tree(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_raw:
            root = Path(temporary_raw)
            revision = self.make_dependency(root / "dependency-source", "mathlib")
            first = self.make_project(root, "first", revision, True)
            second = self.make_project(root, "second", revision, False)
            cache = root / "cache"

            cached = prepare_project(first, cache)
            restored = prepare_project(second, cache)

            self.assertEqual(cached.action, "cached")
            self.assertEqual(restored.action, "restored")
            spec = read_project_spec(second)
            self.assertEqual(package_errors(spec.packages_dir, spec.dependencies), [])
            self.assertNotEqual(spec.packages_dir.resolve(), (cached.cache_entry / "packages").resolve())

    def test_incomplete_checkout_is_preserved_before_restore(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_raw:
            root = Path(temporary_raw)
            revision = self.make_dependency(root / "dependency-source", "mathlib")
            first = self.make_project(root, "first", revision, True)
            second = self.make_project(root, "second", revision, False)
            incomplete = second / ".lake" / "packages" / "mathlib"
            incomplete.mkdir(parents=True)
            (incomplete / "partial").write_text("unfinished\n")
            cache = root / "cache"
            prepare_project(first, cache)

            with self.assertRaises(BootstrapError):
                prepare_project(second, cache)
            restored = prepare_project(second, cache, replace_incomplete=True)

            self.assertEqual(restored.action, "restored")
            self.assertIsNotNone(restored.backup)
            assert restored.backup is not None
            self.assertTrue((restored.backup / "mathlib" / "partial").is_file())

    def test_modified_dependency_is_not_registered(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_raw:
            root = Path(temporary_raw)
            revision = self.make_dependency(root / "dependency-source", "mathlib")
            project = self.make_project(root, "project", revision, True)
            source = project / ".lake" / "packages" / "mathlib" / "Source.lean"
            source.write_text("theorem test : False := by trivial\n")

            with self.assertRaises(BootstrapError):
                prepare_project(project, root / "cache")

    def test_direct_pin_finds_snapshot_before_manifest_exists(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_raw:
            root = Path(temporary_raw)
            revision = self.make_dependency(root / "dependency-source", "mathlib")
            first = self.make_project(root, "first", revision, True)
            cache = root / "cache"
            cached = prepare_project(first, cache)
            project = root / "without-manifest"
            project.mkdir()
            (project / "lean-toolchain").write_text("leanprover/lean4:v4.32.1\n")
            (project / "lakefile.toml").write_text(
                'name = "without-manifest"\n\n'
                '[[require]]\nname = "mathlib"\n'
                'git = "https://example.invalid/mathlib4.git"\n'
                f'rev = "{revision}"\n'
            )

            self.assertEqual(find_compatible_entry(cache, project), cached.cache_entry)


if __name__ == "__main__":
    unittest.main()
