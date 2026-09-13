from __future__ import annotations

import argparse
import base64
import json
import re
import subprocess
import sys
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Sequence

import yaml

try:
    from tools.research_lint import lean_without_comments_and_strings
except ModuleNotFoundError:  # Direct execution starts with tools/ on sys.path.
    from research_lint import lean_without_comments_and_strings


AUTO_START = "<!-- lean-progress:auto:start -->"
AUTO_END = "<!-- lean-progress:auto:end -->"
BUILD_PREFIX = "<!-- lean-progress:build "
BUILD_SUFFIX = " -->"
DECLARATION_PATTERN = re.compile(
    r"(?m)^\s*(?:@\[[^\n]+\]\s*)?"
    r"(?:(?:private|protected|noncomputable)\s+)*"
    r"(?:theorem|lemma|def|abbrev|opaque|axiom|constant|instance|inductive|"
    r"structure|class)\s+([^\s:(]+)"
)
PLACEHOLDER_PATTERN = re.compile(r"\b(?:sorry|admit)\b")


class ProgressError(RuntimeError):
    pass


@dataclass(frozen=True)
class SourceState:
    path: str
    declarations: tuple[str, ...]
    placeholders: int


@dataclass(frozen=True)
class BuildRecord:
    command: str
    status: str
    timestamp: str
    summary: str
    log: str


@dataclass(frozen=True)
class ProjectState:
    name: str
    toolchain: str
    dependencies: tuple[str, ...]
    advertised_results: tuple[str, ...]
    sources: tuple[SourceState, ...]
    git_commit: str
    git_state: str
    build: BuildRecord | None


def now_local() -> str:
    return datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z")


def _run_git(project: Path, arguments: Sequence[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(project), *arguments],
        check=False,
        capture_output=True,
        text=True,
    )


def _project_git_state(project: Path) -> tuple[str, str]:
    top_level = _run_git(project, ["rev-parse", "--show-toplevel"])
    commit = _run_git(project, ["rev-parse", "HEAD"])
    if top_level.returncode != 0 or commit.returncode != 0:
        return "not available", "not a Git worktree"
    root = Path(top_level.stdout.strip()).resolve()
    try:
        relative = project.relative_to(root)
    except ValueError:
        return commit.stdout.strip(), "project is outside detected Git root"
    status = _run_git(root, ["status", "--short", "--", str(relative)])
    if status.returncode != 0:
        return commit.stdout.strip(), "status unavailable"
    lines = [line for line in status.stdout.splitlines() if line.strip()]
    return commit.stdout.strip(), "clean" if not lines else f"modified ({len(lines)} paths)"


def _load_yaml(path: Path) -> dict[str, object]:
    if not path.is_file():
        return {}
    try:
        document = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as error:
        raise ProgressError(f"cannot parse {path}: {error}") from error
    return document if isinstance(document, dict) else {}


def _manifest_state(project: Path) -> tuple[tuple[str, ...], tuple[str, ...], str]:
    formalization = _load_yaml(project / "formalization.yaml")
    project_record = formalization.get("project")
    name = (
        project_record.get("name", project.name)
        if isinstance(project_record, dict)
        else project.name
    )
    if not isinstance(name, str) or not name.strip():
        name = project.name
    status = formalization.get("status")
    raw_results = status.get("main_results", []) if isinstance(status, dict) else []
    advertised: list[str] = []
    if isinstance(raw_results, list):
        for result in raw_results:
            if not isinstance(result, dict):
                continue
            declaration = result.get("declaration")
            source = result.get("file")
            if isinstance(declaration, str):
                suffix = f" ({source})" if isinstance(source, str) else ""
                advertised.append(f"{declaration}{suffix}")

    dependencies: list[str] = []
    lake_manifest = project / "lake-manifest.json"
    if lake_manifest.is_file():
        try:
            document = json.loads(lake_manifest.read_text(encoding="utf-8"))
        except json.JSONDecodeError as error:
            raise ProgressError(f"cannot parse {lake_manifest}: {error}") from error
        for package in document.get("packages", []) if isinstance(document, dict) else []:
            if not isinstance(package, dict) or package.get("type") != "git":
                continue
            package_name = package.get("name")
            revision = package.get("rev")
            if isinstance(package_name, str) and isinstance(revision, str):
                dependencies.append(f"{package_name}@{revision}")
    return tuple(sorted(dependencies)), tuple(advertised), name.strip()


def _source_states(project: Path) -> tuple[SourceState, ...]:
    states: list[SourceState] = []
    for source in sorted(project.rglob("*.lean")):
        if ".lake" in source.parts:
            continue
        relative = str(source.relative_to(project))
        cleaned = lean_without_comments_and_strings(source.read_text(encoding="utf-8"))
        declarations = tuple(DECLARATION_PATTERN.findall(cleaned))
        placeholders = len(PLACEHOLDER_PATTERN.findall(cleaned))
        states.append(SourceState(relative, declarations, placeholders))
    return tuple(states)


def _build_from_progress(text: str) -> BuildRecord | None:
    for line in text.splitlines():
        if line.startswith(BUILD_PREFIX) and line.endswith(BUILD_SUFFIX):
            raw = line[len(BUILD_PREFIX):-len(BUILD_SUFFIX)]
            try:
                decoded = base64.urlsafe_b64decode(raw.encode()).decode()
                data = json.loads(decoded)
                return BuildRecord(**data)
            except (ValueError, UnicodeDecodeError, json.JSONDecodeError, TypeError):
                return None
    return None


def _failure_summary(output: str) -> str:
    meaningful = [line.strip() for line in output.splitlines() if line.strip()]
    errors = [line for line in meaningful if "error:" in line.lower()]
    selected = errors[:3] if errors else meaningful[-3:]
    summary = " | ".join(selected)
    return summary[:600] if summary else "command failed without diagnostic output"


def run_build(project: Path) -> BuildRecord:
    command = ["lake", "build"]
    process = subprocess.run(
        command,
        cwd=project,
        check=False,
        capture_output=True,
        text=True,
    )
    log_dir = project / ".lake" / "progress"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / "last-build.log"
    output = process.stdout + process.stderr
    log_path.write_text(output, encoding="utf-8")
    status = "pass" if process.returncode == 0 else "fail"
    summary = "build completed successfully" if process.returncode == 0 else _failure_summary(output)
    return BuildRecord(
        command="lake build",
        status=status,
        timestamp=datetime.now(timezone.utc).isoformat(),
        summary=summary,
        log=str(log_path.relative_to(project)),
    )


def collect_state(project: Path, previous: str = "", build: bool = False) -> ProjectState:
    project = project.expanduser().resolve()
    if not project.is_dir():
        raise ProgressError(f"project directory does not exist: {project}")
    toolchain_path = project / "lean-toolchain"
    if not toolchain_path.is_file():
        raise ProgressError(f"missing {toolchain_path}")
    if not any((project / name).is_file() for name in ("lakefile.toml", "lakefile.lean")):
        raise ProgressError(f"missing Lake configuration in {project}")
    dependencies, advertised, name = _manifest_state(project)
    git_commit, git_state = _project_git_state(project)
    build_record = run_build(project) if build else _build_from_progress(previous)
    return ProjectState(
        name=name,
        toolchain=toolchain_path.read_text(encoding="utf-8").strip(),
        dependencies=dependencies,
        advertised_results=advertised,
        sources=_source_states(project),
        git_commit=git_commit,
        git_state=git_state,
        build=build_record,
    )


def render_snapshot(state: ProjectState) -> str:
    total_placeholders = sum(source.placeholders for source in state.sources)
    total_declarations = sum(len(source.declarations) for source in state.sources)
    lines = [
        AUTO_START,
        "",
        f"- Pinned toolchain: `{state.toolchain}`",
        f"- Git commit: `{state.git_commit}`",
        f"- Project Git state before this update: `{state.git_state}`",
        f"- Lean source files: {len(state.sources)}",
        f"- Named declarations detected: {total_declarations}",
        f"- Placeholders detected: {total_placeholders}",
    ]
    if state.dependencies:
        lines.append("- Pinned Git dependencies:")
        lines.extend(f"  - `{dependency}`" for dependency in state.dependencies)
    else:
        lines.append("- Pinned Git dependencies: not recorded")
    if state.advertised_results:
        lines.append("- Advertised formal results:")
        lines.extend(f"  - `{result}`" for result in state.advertised_results)
    else:
        lines.append("- Advertised formal results: none")
    if state.build is None:
        lines.append("- Last recorded build: not recorded")
    else:
        build_json = json.dumps(asdict(state.build), sort_keys=True, separators=(",", ":"))
        encoded_build = base64.urlsafe_b64encode(build_json.encode()).decode()
        safe_summary = state.build.summary.replace("`", "'").replace("<", "&lt;")
        lines.extend(
            [
                f"- Last recorded build: `{state.build.status}` at `{state.build.timestamp}`",
                f"- Build command: `{state.build.command}`",
                f"- Build summary: {safe_summary}",
                f"- Local build log: `{state.build.log}`",
                f"{BUILD_PREFIX}{encoded_build}{BUILD_SUFFIX}",
            ]
        )
    lines.extend(["", "| Lean source | Declarations | Placeholders |", "|---|---:|---:|"])
    if state.sources:
        for source in state.sources:
            lines.append(
                f"| `{source.path}` | {len(source.declarations)} | {source.placeholders} |"
            )
    else:
        lines.append("| none | 0 | 0 |")
    lines.extend(["", AUTO_END])
    return "\n".join(lines)


def initial_progress(state: ProjectState, target: str) -> str:
    safe_target = target.strip().replace("`", "'") or "<thread>:<claim-id>"
    return f"""# Lean progress: {state.name}

Updated: {now_local()}

Project state: formalization-in-progress

Canonical target: `{safe_target}`

This file records the present working state. It is not proof evidence, a build
certificate, or an informal-alignment verdict. Git records earlier states.

## Current target

Describe the exact declaration and informal statement currently being formalized.

## Established in Lean

- Record helper declarations that currently compile and their exact scope.

## Current obstruction

- State the first failing goal, missing lemma, elaboration error, or alignment issue.

## Next action

- Record one concrete next step that could change the present state.

## Informal alignment

Status: pending

Record any known mismatch or unreviewed choice of hypotheses, quantifiers,
conventions, or conclusion.

## Automated snapshot

{render_snapshot(state)}
"""


def update_progress(text: str, state: ProjectState) -> str:
    if text.count(AUTO_START) != 1 or text.count(AUTO_END) != 1:
        raise ProgressError("PROGRESS.md must contain exactly one automated snapshot block")
    start = text.index(AUTO_START)
    end = text.index(AUTO_END, start) + len(AUTO_END)
    updated = text[:start] + render_snapshot(state) + text[end:]
    timestamp = f"Updated: {now_local()}"
    if re.search(r"(?m)^Updated:.*$", updated):
        updated = re.sub(r"(?m)^Updated:.*$", timestamp, updated, count=1)
    else:
        updated = updated.replace("\n", f"\n\n{timestamp}\n", 1)
    return updated


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Report or update the present state of a pinned Lean formalization."
    )
    parser.add_argument("--project", type=Path, default=Path.cwd())
    parser.add_argument("--write", action="store_true", help="create or update PROGRESS.md")
    parser.add_argument("--build", action="store_true", help="run lake build and record the result")
    parser.add_argument(
        "--target",
        default="",
        help="canonical claim locator used when creating PROGRESS.md",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    arguments = build_parser().parse_args(argv)
    project = arguments.project.expanduser().resolve()
    progress_path = project / "PROGRESS.md"
    previous = progress_path.read_text(encoding="utf-8") if progress_path.is_file() else ""
    if arguments.build and not arguments.write:
        print("lean progress failed: --build requires --write", file=sys.stderr)
        return 2
    if arguments.write and not previous and not arguments.target.strip():
        print(
            "lean progress failed: creating PROGRESS.md requires --target",
            file=sys.stderr,
        )
        return 2
    try:
        state = collect_state(project, previous=previous, build=arguments.build)
        if arguments.write:
            if previous:
                output = update_progress(previous, state)
            else:
                output = initial_progress(state, arguments.target)
            progress_path.write_text(output, encoding="utf-8")
            print(f"updated: {progress_path}")
        else:
            print(render_snapshot(state))
    except (OSError, ProgressError) as error:
        print(f"lean progress failed: {error}", file=sys.stderr)
        return 2
    if state.build is not None and arguments.build and state.build.status == "fail":
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
