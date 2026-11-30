from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Sequence

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10 can still use committed manifests.
    tomllib = None  # type: ignore[assignment]


CACHE_ENV = "MATH_RESEARCH_HARNESS_LEAN_CACHE_DIR"
CACHE_SCHEMA = 1


class BootstrapError(RuntimeError):
    pass


@dataclass(frozen=True)
class GitDependency:
    name: str
    url: str
    rev: str
    sub_dir: str | None

    def as_key_data(self) -> dict[str, str | None]:
        return {
            "name": self.name,
            "url": self.url,
            "rev": self.rev,
            "subDir": self.sub_dir,
        }


@dataclass(frozen=True)
class ProjectSpec:
    project: Path
    toolchain: str
    packages_dir: Path
    dependencies: tuple[GitDependency, ...]
    cache_key: str
    key_data: dict[str, object]


@dataclass(frozen=True)
class BootstrapResult:
    action: str
    project_packages: Path
    cache_entry: Path
    copy_method: str | None = None
    backup: Path | None = None


def default_cache_dir() -> Path:
    configured = os.environ.get(CACHE_ENV)
    if configured:
        return Path(configured).expanduser()
    if platform.system() == "Darwin":
        return Path.home() / "Library" / "Caches" / "math-research-harness" / "lean"
    xdg_cache = os.environ.get("XDG_CACHE_HOME")
    base = Path(xdg_cache).expanduser() if xdg_cache else Path.home() / ".cache"
    return base / "math-research-harness" / "lean"


def _load_manifest(project: Path) -> dict[str, object]:
    manifest_path = project / "lake-manifest.json"
    if not manifest_path.is_file():
        raise BootstrapError(
            f"missing {manifest_path}; run this command with --fetch for the first setup"
        )
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise BootstrapError(f"cannot read {manifest_path}: {error}") from error
    if not isinstance(manifest, dict):
        raise BootstrapError(f"{manifest_path} does not contain a JSON object")
    return manifest


def _direct_requirements(project: Path) -> tuple[dict[str, str], ...]:
    config_path = project / "lakefile.toml"
    if not config_path.is_file() or tomllib is None:
        return ()
    try:
        config = tomllib.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as error:
        raise BootstrapError(f"cannot read {config_path}: {error}") from error
    raw_requirements = config.get("require", [])
    if not isinstance(raw_requirements, list):
        return ()
    requirements: list[dict[str, str]] = []
    for raw in raw_requirements:
        if not isinstance(raw, dict):
            continue
        name = raw.get("name")
        revision = raw.get("rev")
        if not isinstance(name, str) or not isinstance(revision, str):
            continue
        requirement = {"name": name, "rev": revision}
        url = raw.get("git")
        if isinstance(url, str):
            requirement["url"] = url
        requirements.append(requirement)
    return tuple(requirements)


def _safe_packages_dir(project: Path, manifest: dict[str, object]) -> Path:
    raw = manifest.get("packagesDir", ".lake/packages")
    if not isinstance(raw, str) or not raw:
        raise BootstrapError("lake-manifest.json has an invalid packagesDir")
    relative = Path(raw)
    if relative.is_absolute():
        raise BootstrapError("packagesDir must be project-relative for safe bootstrapping")
    project_resolved = project.resolve()
    candidate = (project_resolved / relative).resolve(strict=False)
    try:
        candidate.relative_to(project_resolved)
    except ValueError as error:
        raise BootstrapError("packagesDir escapes the Lean project") from error
    return candidate


def _git_dependencies(manifest: dict[str, object]) -> tuple[GitDependency, ...]:
    raw_packages = manifest.get("packages")
    if not isinstance(raw_packages, list):
        raise BootstrapError("lake-manifest.json has no package list")
    dependencies: list[GitDependency] = []
    for raw in raw_packages:
        if not isinstance(raw, dict) or raw.get("type") != "git":
            continue
        name = raw.get("name")
        url = raw.get("url")
        rev = raw.get("rev")
        sub_dir = raw.get("subDir")
        if not isinstance(name, str) or not name or Path(name).name != name:
            raise BootstrapError("git dependency has an unsafe or missing name")
        if not isinstance(url, str) or not isinstance(rev, str) or not rev:
            raise BootstrapError(f"git dependency {name!r} lacks a URL or revision")
        if sub_dir is not None and not isinstance(sub_dir, str):
            raise BootstrapError(f"git dependency {name!r} has an invalid subDir")
        dependencies.append(GitDependency(name, url, rev, sub_dir))
    if not dependencies:
        raise BootstrapError("lake-manifest.json has no pinned git dependencies")
    return tuple(sorted(dependencies, key=lambda item: (item.name, item.url, item.rev)))


def read_project_spec(project: Path) -> ProjectSpec:
    project = project.expanduser().resolve()
    toolchain_path = project / "lean-toolchain"
    if not toolchain_path.is_file():
        raise BootstrapError(f"missing {toolchain_path}")
    toolchain = toolchain_path.read_text(encoding="utf-8").strip()
    if not toolchain:
        raise BootstrapError(f"empty {toolchain_path}")
    manifest = _load_manifest(project)
    dependencies = _git_dependencies(manifest)
    key_data: dict[str, object] = {
        "schema": CACHE_SCHEMA,
        "toolchain": toolchain,
        "platform": platform.system(),
        "machine": platform.machine(),
        "dependencies": [item.as_key_data() for item in dependencies],
    }
    encoded = json.dumps(key_data, sort_keys=True, separators=(",", ":")).encode()
    cache_key = hashlib.sha256(encoded).hexdigest()
    return ProjectSpec(
        project=project,
        toolchain=toolchain,
        packages_dir=_safe_packages_dir(project, manifest),
        dependencies=dependencies,
        cache_key=cache_key,
        key_data=key_data,
    )


def _git_head(repository: Path) -> str | None:
    process = subprocess.run(
        ["git", "-C", str(repository), "rev-parse", "HEAD"],
        check=False,
        capture_output=True,
        text=True,
    )
    if process.returncode != 0:
        return None
    return process.stdout.strip()


def _working_tree_changes(repository: Path) -> str | None:
    process = subprocess.run(
        ["git", "-C", str(repository), "status", "--porcelain"],
        check=False,
        capture_output=True,
        text=True,
    )
    if process.returncode != 0:
        return None
    return process.stdout.strip()


def package_errors(packages_dir: Path, dependencies: Sequence[GitDependency]) -> list[str]:
    if not packages_dir.is_dir():
        return [f"missing packages directory {packages_dir}"]
    errors: list[str] = []
    for dependency in dependencies:
        repository = packages_dir / dependency.name
        actual = _git_head(repository)
        if actual is None:
            errors.append(f"{dependency.name}: missing or incomplete git checkout")
        elif actual != dependency.rev:
            errors.append(
                f"{dependency.name}: expected {dependency.rev}, found {actual}"
            )
        elif _working_tree_changes(repository):
            errors.append(f"{dependency.name}: dependency working tree is modified")
    return errors


def _copy_tree(source: Path, destination: Path) -> str:
    if destination.exists() or destination.is_symlink():
        raise BootstrapError(f"copy destination already exists: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    commands: list[tuple[str, list[str]]] = []
    if platform.system() == "Darwin":
        commands.append(("copy-on-write", ["cp", "-cR", str(source), str(destination)]))
    elif platform.system() == "Linux":
        commands.append(
            ("copy-on-write", ["cp", "-a", "--reflink=always", str(source), str(destination)])
        )
    for method, command in commands:
        process = subprocess.run(command, check=False, capture_output=True, text=True)
        if process.returncode == 0:
            return method
        if destination.exists():
            shutil.rmtree(destination)
    shutil.copytree(source, destination, symlinks=True)
    return "full-copy"


def _cache_entry(cache_root: Path, spec: ProjectSpec) -> Path:
    return cache_root / "entries" / spec.cache_key


def _normalized_url(url: str) -> str:
    normalized = url.rstrip("/")
    return normalized[:-4] if normalized.endswith(".git") else normalized


def _marker_dependencies(marker: dict[str, object]) -> tuple[GitDependency, ...]:
    key_data = marker.get("keyData")
    if not isinstance(key_data, dict):
        return ()
    raw_dependencies = key_data.get("dependencies")
    if not isinstance(raw_dependencies, list):
        return ()
    dependencies: list[GitDependency] = []
    for raw in raw_dependencies:
        if not isinstance(raw, dict):
            return ()
        name = raw.get("name")
        url = raw.get("url")
        rev = raw.get("rev")
        sub_dir = raw.get("subDir")
        if not isinstance(name, str) or not isinstance(url, str) or not isinstance(rev, str):
            return ()
        if sub_dir is not None and not isinstance(sub_dir, str):
            return ()
        dependencies.append(GitDependency(name, url, rev, sub_dir))
    return tuple(dependencies)


def find_compatible_entry(cache_root: Path, project: Path) -> Path | None:
    requirements = _direct_requirements(project)
    if not requirements:
        return None
    toolchain_path = project / "lean-toolchain"
    if not toolchain_path.is_file():
        return None
    toolchain = toolchain_path.read_text(encoding="utf-8").strip()
    matches: list[Path] = []
    entries_dir = cache_root.expanduser().resolve() / "entries"
    if not entries_dir.is_dir():
        return None
    for entry in entries_dir.iterdir():
        marker_path = entry / "complete.json"
        try:
            marker = json.loads(marker_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        key_data = marker.get("keyData")
        if not isinstance(key_data, dict):
            continue
        if (
            key_data.get("toolchain") != toolchain
            or key_data.get("platform") != platform.system()
            or key_data.get("machine") != platform.machine()
        ):
            continue
        dependencies = _marker_dependencies(marker)
        by_name = {dependency.name: dependency for dependency in dependencies}
        compatible = True
        for requirement in requirements:
            dependency = by_name.get(requirement["name"])
            if dependency is None or dependency.rev != requirement["rev"]:
                compatible = False
                break
            if "url" in requirement and _normalized_url(dependency.url) != _normalized_url(
                requirement["url"]
            ):
                compatible = False
                break
        if compatible and not package_errors(entry / "packages", dependencies):
            matches.append(entry)
    if len(matches) > 1:
        raise BootstrapError(
            "multiple shared snapshots match the direct Lake requirements; "
            "create lake-manifest.json to select the complete graph"
        )
    return matches[0] if matches else None


def _marker_matches(entry: Path, spec: ProjectSpec) -> bool:
    marker_path = entry / "complete.json"
    try:
        marker = json.loads(marker_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    return marker.get("key") == spec.cache_key and marker.get("keyData") == spec.key_data


def cache_errors(entry: Path, spec: ProjectSpec) -> list[str]:
    if not entry.is_dir():
        return [f"missing cache entry {entry}"]
    if not _marker_matches(entry, spec):
        return [f"cache entry {entry} has no matching completion marker"]
    return package_errors(entry / "packages", spec.dependencies)


def _write_marker(entry: Path, spec: ProjectSpec, copy_method: str) -> None:
    marker = {
        "schema": CACHE_SCHEMA,
        "key": spec.cache_key,
        "keyData": spec.key_data,
        "createdAt": datetime.now(timezone.utc).isoformat(),
        "copyMethod": copy_method,
    }
    (entry / "complete.json").write_text(
        json.dumps(marker, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _create_cache_snapshot(cache_root: Path, spec: ProjectSpec) -> tuple[Path, str]:
    entry = _cache_entry(cache_root, spec)
    if not cache_errors(entry, spec):
        return entry, "existing"
    entries_dir = cache_root / "entries"
    locks_dir = cache_root / "locks"
    entries_dir.mkdir(parents=True, exist_ok=True)
    locks_dir.mkdir(parents=True, exist_ok=True)
    lock = locks_dir / f"{spec.cache_key}.lock"
    try:
        lock.mkdir()
    except FileExistsError as error:
        raise BootstrapError(
            f"cache entry {spec.cache_key[:12]} is being prepared by another process"
        ) from error
    temporary = Path(tempfile.mkdtemp(prefix=f".{spec.cache_key}.", dir=entries_dir))
    try:
        method = _copy_tree(spec.packages_dir, temporary / "packages")
        copied_errors = package_errors(temporary / "packages", spec.dependencies)
        if copied_errors:
            raise BootstrapError("copied cache is invalid: " + "; ".join(copied_errors))
        _write_marker(temporary, spec, method)
        if entry.exists():
            if cache_errors(entry, spec):
                raise BootstrapError(f"invalid cache entry already exists: {entry}")
            shutil.rmtree(temporary)
        else:
            os.replace(temporary, entry)
        return entry, method
    finally:
        if temporary.exists():
            shutil.rmtree(temporary)
        lock.rmdir()


def _backup_incomplete(packages_dir: Path) -> Path:
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    candidate = packages_dir.with_name(f"{packages_dir.name}.incomplete-{timestamp}")
    counter = 1
    while candidate.exists() or candidate.is_symlink():
        candidate = packages_dir.with_name(
            f"{packages_dir.name}.incomplete-{timestamp}-{counter}"
        )
        counter += 1
    os.replace(packages_dir, candidate)
    return candidate


def _run_fetch(project: Path) -> None:
    manifest = project / "lake-manifest.json"
    locked = manifest.read_bytes() if manifest.is_file() else None
    try:
        if locked is None:
            subprocess.run(["lake", "--keep-toolchain", "update"], cwd=project, check=True)
        else:
            # Loading a workspace materializes the revisions in its manifest.
            # "lake update" resolves the original branches again.
            subprocess.run(["lake", "env", "lean", "--version"], cwd=project, check=True)
        dependencies = _git_dependencies(_load_manifest(project))
        if any(dependency.name == "mathlib" for dependency in dependencies):
            subprocess.run(["lake", "exe", "cache", "get"], cwd=project, check=True)
    finally:
        if locked is not None and (not manifest.is_file() or manifest.read_bytes() != locked):
            with tempfile.NamedTemporaryFile(dir=project, delete=False) as backup:
                backup.write(locked)
            os.replace(backup.name, manifest)
            raise BootstrapError("Lake changed the locked manifest; restored its original contents")


def prepare_project(
    project: Path,
    cache_root: Path,
    *,
    fetch: bool = False,
    replace_incomplete: bool = False,
) -> BootstrapResult:
    project = project.expanduser().resolve()
    cache_root = cache_root.expanduser().resolve()
    if not (project / "lake-manifest.json").is_file():
        backup: Path | None = None
        packages_dir = project / ".lake" / "packages"
        compatible_entry = find_compatible_entry(cache_root, project)
        if packages_dir.exists() or packages_dir.is_symlink():
            if not replace_incomplete:
                raise BootstrapError(
                    "lake-manifest.json is missing and project packages already exist; "
                    "inspect them, then use --replace-incomplete"
                )
            backup = _backup_incomplete(packages_dir)
        if compatible_entry is not None:
            method = _copy_tree(compatible_entry / "packages", packages_dir)
            subprocess.run(["lake", "update"], cwd=project, check=True)
            spec = read_project_spec(project)
            if compatible_entry.name != spec.cache_key:
                raise BootstrapError(
                    "generated manifest does not match the restored dependency snapshot"
                )
            restored_errors = package_errors(spec.packages_dir, spec.dependencies)
            if restored_errors:
                raise BootstrapError(
                    "restored packages are incomplete: " + "; ".join(restored_errors)
                )
            return BootstrapResult(
                "restored-and-manifested",
                spec.packages_dir,
                compatible_entry,
                method,
                backup,
            )
        if not fetch:
            raise BootstrapError(
                "lake-manifest.json is missing and no compatible snapshot was found; "
                "use --fetch to create the pinned environment"
            )
        _run_fetch(project)
        spec = read_project_spec(project)
        fetched_errors = package_errors(spec.packages_dir, spec.dependencies)
        if fetched_errors:
            raise BootstrapError("fetched packages are incomplete: " + "; ".join(fetched_errors))
        created_entry, method = _create_cache_snapshot(cache_root, spec)
        return BootstrapResult(
            "fetched-and-cached",
            spec.packages_dir,
            created_entry,
            method,
            backup,
        )
    spec = read_project_spec(project)
    entry = _cache_entry(cache_root, spec)
    project_errors = package_errors(spec.packages_dir, spec.dependencies)
    entry_errors = cache_errors(entry, spec)

    if not project_errors:
        if not entry_errors:
            return BootstrapResult("ready", spec.packages_dir, entry)
        if entry.exists():
            raise BootstrapError("existing cache entry is invalid: " + "; ".join(entry_errors))
        created_entry, method = _create_cache_snapshot(cache_root, spec)
        return BootstrapResult("cached", spec.packages_dir, created_entry, method)

    backup: Path | None = None
    if spec.packages_dir.exists() or spec.packages_dir.is_symlink():
        if not replace_incomplete:
            raise BootstrapError(
                "project packages are incomplete: "
                + "; ".join(project_errors)
                + "; rerun with --replace-incomplete to preserve them as a backup"
            )
        backup = _backup_incomplete(spec.packages_dir)

    if entry_errors:
        if entry.exists():
            raise BootstrapError("existing cache entry is invalid: " + "; ".join(entry_errors))
        if not fetch:
            raise BootstrapError(
                "no matching shared snapshot; rerun with --fetch to obtain the pinned dependencies"
            )
        _run_fetch(project)
        refreshed = read_project_spec(project)
        if refreshed.cache_key != spec.cache_key:
            raise BootstrapError("dependency fetch changed the pinned dependency graph")
        fetched_errors = package_errors(refreshed.packages_dir, refreshed.dependencies)
        if fetched_errors:
            raise BootstrapError("fetched packages are incomplete: " + "; ".join(fetched_errors))
        created_entry, method = _create_cache_snapshot(cache_root, refreshed)
        return BootstrapResult(
            "fetched-and-cached",
            refreshed.packages_dir,
            created_entry,
            method,
            backup,
        )

    method = _copy_tree(entry / "packages", spec.packages_dir)
    hydrated_errors = package_errors(spec.packages_dir, spec.dependencies)
    if hydrated_errors:
        raise BootstrapError("restored packages are invalid: " + "; ".join(hydrated_errors))
    return BootstrapResult("restored", spec.packages_dir, entry, method, backup)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Prepare a pinned Lake dependency tree from a shared immutable snapshot. "
            "The project's .lake directory remains independent."
        )
    )
    parser.add_argument(
        "--project",
        type=Path,
        default=Path.cwd(),
        help="Lean project directory (default: current directory)",
    )
    parser.add_argument(
        "--cache-dir",
        type=Path,
        default=None,
        help=f"shared cache root (default: ${CACHE_ENV} or the user cache directory)",
    )
    parser.add_argument(
        "--fetch",
        action="store_true",
        help="fetch locked dependencies, or resolve them when creating a new manifest",
    )
    parser.add_argument(
        "--replace-incomplete",
        action="store_true",
        help="move an incomplete packages directory aside before restoring",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    arguments = build_parser().parse_args(argv)
    cache_root = arguments.cache_dir or default_cache_dir()
    try:
        result = prepare_project(
            arguments.project,
            cache_root,
            fetch=arguments.fetch,
            replace_incomplete=arguments.replace_incomplete,
        )
    except (BootstrapError, OSError, subprocess.CalledProcessError) as error:
        print(f"lean bootstrap failed: {error}", file=sys.stderr)
        return 2
    print(f"action: {result.action}")
    print(f"project packages: {result.project_packages}")
    print(f"shared snapshot: {result.cache_entry}")
    if result.copy_method:
        print(f"copy method: {result.copy_method}")
    if result.backup:
        print(f"incomplete backup: {result.backup}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
