from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from dataclasses import asdict, dataclass, replace
from pathlib import Path

import yaml

try:
    from tools import writing_compliance
    from tools.manuscript_labels import claim_label_problems
    from tools.research_records import (
        EVIDENCE_STATUSES,
        RESEARCH_MODES,
        THREAD_STATUSES,
        WORK_STATES,
        Claim,
        discover_threads,
        parse_claims,
        parse_index,
        parse_paper_claims,
        field_value,
        without_fenced_code,
    )
    from tools.review_snapshot import GENERATED_DIRS, KICHO_OUTPUT_DIRS, local_file, record_problems
except ModuleNotFoundError:  # Direct execution starts with tools/ on sys.path.
    import writing_compliance
    from manuscript_labels import claim_label_problems
    from research_records import (
        EVIDENCE_STATUSES,
        RESEARCH_MODES,
        THREAD_STATUSES,
        WORK_STATES,
        Claim,
        discover_threads,
        parse_claims,
        parse_index,
        parse_paper_claims,
        field_value,
        without_fenced_code,
    )
    from review_snapshot import GENERATED_DIRS, KICHO_OUTPUT_DIRS, local_file, record_problems


@dataclass(frozen=True)
class Issue:
    code: str
    path: str
    message: str
    severity: str = "error"


FORMAL_RECORD_HEADINGS = (
    "## Formal statement",
    "## Informal alignment",
    "## Verification",
    "## Trust boundary",
    "## Reproduction",
)

FORMAL_PROGRESS_HEADINGS = (
    "## Current target",
    "## Established in Lean",
    "## Current obstruction",
    "## Next action",
    "## Informal alignment",
    "## Automated snapshot",
)
FORMAL_PROGRESS_STATES = {
    "proof-repair-in-progress",
    "statement-needs-revision",
    "formalization-in-progress",
    "formal-statement-needs-review",
}
FORMAL_PROGRESS_AUTO_START = "<!-- lean-progress:auto:start -->"
FORMAL_PROGRESS_AUTO_END = "<!-- lean-progress:auto:end -->"


def formal_record_field(text: str, name: str) -> str | None:
    match = re.search(rf"(?m)^{re.escape(name)}:\s*`?([^`\n]+)`?\s*$", text)
    return match.group(1).strip() if match else None


def formal_project_target(text: str) -> str | None:
    match = re.search(r"(?m)^Formal project:\s*\[[^]]+\]\(([^)]+)\)\s*$", text)
    return match.group(1).split("#", 1)[0] if match else None


def lean_without_comments_and_strings(text: str) -> str:
    output: list[str] = []
    index = 0
    block_depth = 0
    in_line_comment = False
    in_string = False
    escaped = False
    while index < len(text):
        pair = text[index:index + 2]
        character = text[index]
        if in_line_comment:
            if character == "\n":
                in_line_comment = False
                output.append(character)
            else:
                output.append(" ")
        elif block_depth:
            if pair == "/-":
                block_depth += 1
                output.extend((" ", " "))
                index += 1
            elif pair == "-/":
                block_depth -= 1
                output.extend((" ", " "))
                index += 1
            else:
                output.append("\n" if character == "\n" else " ")
        elif in_string:
            output.append("\n" if character == "\n" else " ")
            if escaped:
                escaped = False
            elif character == "\\":
                escaped = True
            elif character == '"':
                in_string = False
        elif pair == "--":
            in_line_comment = True
            output.extend((" ", " "))
            index += 1
        elif pair == "/-":
            block_depth = 1
            output.extend((" ", " "))
            index += 1
        elif character == '"':
            in_string = True
            output.append(" ")
        else:
            output.append(character)
        index += 1
    return "".join(output)


def lean_source_declarations(source: Path) -> set[str]:
    """Lightweight inventory for ordinary checks. Strict checks use Lean itself."""
    scopes: list[str] = []
    names = set()
    name = r"(?:«[^»]+»|[\w'!?]+)(?:\.(?:«[^»]+»|[\w'!?]+))*"
    commands = re.compile(r"(?m)^[ \t]*(?:noncomputable\s+)?(namespace|section|end)\b"
                          rf"(?:[ \t]+({name}))?|\b(?:theorem|lemma|def|abbrev|opaque)\s+({name})")
    text = lean_without_comments_and_strings(source.read_text(encoding="utf-8"))
    for command in commands.finditer(text):
        scope, identifier, declaration = command.groups()
        if scope == "namespace":
            scopes.append(identifier or "")
        elif scope == "section":
            scopes.append("")
        elif scope == "end":
            if scopes:
                scopes.pop()
        elif declaration.startswith("_root_."):
            names.add(declaration.removeprefix("_root_."))
        else:
            names.add(".".join(part for part in [*scopes, declaration] if part))
    return names


def compiled_lean_declarations(project: Path, source: Path) -> set[str]:
    """Read the declarations elaborated in this file, excluding its imports."""
    with tempfile.TemporaryDirectory(prefix="lean-declarations-") as directory:
        index = Path(directory) / "source.ilean"
        command = ["lean", "-i", str(index), str(source.relative_to(project))]
        env = os.environ.copy()
        if (project / "lake-manifest.json").is_file():
            command = ["lake", "env", *command]
        else:
            paths = [str(project / ".lake/build/lib/lean"), env.get("LEAN_PATH", "")]
            env["LEAN_PATH"] = os.pathsep.join(path for path in paths if path)
        run = subprocess.run(command, cwd=project, env=env, text=True, capture_output=True)
        if run.returncode:
            raise ValueError((run.stdout + run.stderr).strip()[-1000:] or "Lean failed")
        declarations = json.loads(index.read_text(encoding="utf-8")).get("decls")
        if not isinstance(declarations, dict):
            raise ValueError("Lean did not produce a declaration index for this source")
        return set(declarations)


def lint_formalization_manifests(
    root: Path,
    issues: list[Issue],
    *, strict: bool = False,
) -> dict[Path, set[str]]:
    projects: dict[Path, set[str]] = {}
    manifests = sorted((root / "formalizations").glob("**/formalization.yaml"))
    for manifest_path in manifests:
        project = manifest_path.parent.resolve()
        declarations: set[str] = set()
        projects[project] = declarations
        advertised: set[str] = set()
        source_names: dict[Path, set[str]] = {}
        try:
            document = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
        except yaml.YAMLError as error:
            add(
                issues,
                "formalization.invalid-yaml",
                manifest_path,
                f"cannot parse manifest: {error}",
                root,
            )
            continue
        if not isinstance(document, dict):
            add(
                issues,
                "formalization.invalid-document",
                manifest_path,
                "manifest root must be a mapping",
                root,
            )
            continue
        if not isinstance(document.get("version"), str):
            add(
                issues,
                "formalization.missing-version",
                manifest_path,
                "manifest requires a string version",
                root,
            )
        project_record = document.get("project")
        if not (
            isinstance(project_record, dict)
            and isinstance(project_record.get("name"), str)
            and project_record["name"].strip()
        ):
            add(
                issues,
                "formalization.missing-project-name",
                manifest_path,
                "manifest requires project.name",
                root,
            )
        toolchain_path = project / "lean-toolchain"
        if not toolchain_path.is_file():
            add(
                issues,
                "formalization.missing-toolchain",
                manifest_path,
                "durable Lean project requires lean-toolchain",
                root,
            )
        elif toolchain_path.read_text(encoding="utf-8").strip() in {
            "stable",
            "nightly",
        }:
            add(
                issues,
                "formalization.unpinned-toolchain",
                toolchain_path,
                "lean-toolchain must name an exact release or dated toolchain",
                root,
            )
        if not any(
            (project / name).is_file()
            for name in ("lakefile.toml", "lakefile.lean")
        ):
            add(
                issues,
                "formalization.missing-lakefile",
                manifest_path,
                "durable Lean project requires lakefile.toml or lakefile.lean",
                root,
            )
        status = document.get("status")
        if isinstance(status, dict) and status.get("sorry_count") != 0:
            add(
                issues,
                "formalization.nonzero-project-sorry-count",
                manifest_path,
                "status.sorry_count must be 0 for a durable verified project",
                root,
            )
        if isinstance(status, dict) and status.get("sorry_in_definitions", 0) != 0:
            add(
                issues,
                "formalization.sorry-in-definitions",
                manifest_path,
                "status.sorry_in_definitions must be 0",
                root,
            )
        results = status.get("main_results") if isinstance(status, dict) else None
        if not isinstance(results, list) or not results:
            add(
                issues,
                "formalization.missing-results",
                manifest_path,
                "status.main_results must be a nonempty list",
                root,
            )
            continue
        for index, result in enumerate(results, start=1):
            label = f"status.main_results[{index}]"
            if not isinstance(result, dict):
                add(
                    issues,
                    "formalization.invalid-result",
                    manifest_path,
                    f"{label} must be a mapping",
                    root,
                )
                continue
            declaration = result.get("declaration")
            source_raw = result.get("file")
            sorry_count = result.get("sorry_count")
            axioms = result.get("axioms")
            if not isinstance(declaration, str) or not declaration.strip():
                add(
                    issues,
                    "formalization.missing-declaration",
                    manifest_path,
                    f"{label} requires declaration",
                    root,
                )
                continue
            declaration = declaration.strip()
            if declaration in advertised:
                add(
                    issues,
                    "formalization.duplicate-declaration",
                    manifest_path,
                    f"duplicate declaration: {declaration}",
                    root,
                )
            advertised.add(declaration)
            if sorry_count != 0:
                add(
                    issues,
                    "formalization.nonzero-sorry-count",
                    manifest_path,
                    f"{declaration} must record sorry_count: 0",
                    root,
                )
            if not isinstance(axioms, list) or not all(
                isinstance(axiom, str) for axiom in axioms
            ):
                add(
                    issues,
                    "formalization.invalid-axioms",
                    manifest_path,
                    f"{declaration} requires a list of compiler-visible axioms",
                    root,
                )
            if not isinstance(source_raw, str) or not source_raw.strip():
                add(
                    issues,
                    "formalization.missing-source",
                    manifest_path,
                    f"{declaration} requires a source file",
                    root,
                )
                continue
            source = (project / source_raw).resolve()
            try:
                source.relative_to(project)
            except ValueError:
                add(
                    issues,
                    "formalization.source-escapes-project",
                    manifest_path,
                    f"source for {declaration} escapes its project: {source_raw}",
                    root,
                )
                continue
            if not source.is_file():
                add(
                    issues,
                    "formalization.missing-source",
                    manifest_path,
                    f"source for {declaration} does not exist: {source_raw}",
                    root,
                )
                continue
            if source not in source_names:
                try:
                    source_names[source] = (compiled_lean_declarations(project, source)
                                            if strict else lean_source_declarations(source))
                except (OSError, ValueError) as error:
                    source_names[source] = set()
                    add(issues, "formalization.source-check-failed", source, str(error), root)
            if declaration not in source_names[source]:
                add(
                    issues,
                    "formalization.declaration-not-in-source",
                    source,
                    f"listed declaration was not found: {declaration}",
                    root,
                )
            else:
                declarations.add(declaration)
            comparator_raw = result.get("comparator_config")
            if comparator_raw is not None:
                if not isinstance(comparator_raw, str) or not comparator_raw.strip():
                    add(
                        issues,
                        "formalization.invalid-comparator",
                        manifest_path,
                        f"{declaration} comparator_config must be a path or omitted",
                        root,
                    )
                else:
                    comparator = (project / comparator_raw).resolve()
                    try:
                        comparator.relative_to(project)
                    except ValueError:
                        add(
                            issues,
                            "formalization.comparator-escapes-project",
                            manifest_path,
                            f"comparator for {declaration} escapes its project: {comparator_raw}",
                            root,
                        )
                    else:
                        if not comparator.is_file():
                            add(
                                issues,
                                "formalization.missing-comparator",
                                manifest_path,
                                f"comparator config for {declaration} does not exist: {comparator_raw}",
                                root,
                            )
    return projects


def add(issues: list[Issue], code: str, path: Path, message: str, root: Path) -> None:
    try:
        display = str(path.relative_to(root))
    except ValueError:
        display = str(path)
    issues.append(Issue(code, display, message))


def lint_formalization_progress(root: Path, issues: list[Issue]) -> None:
    for progress_path in sorted((root / "formalizations").glob("**/PROGRESS.md")):
        project = progress_path.parent
        text = progress_path.read_text(encoding="utf-8")
        if not (project / "lean-toolchain").is_file() or not (
            (project / "lakefile.toml").is_file()
            or (project / "lakefile.lean").is_file()
        ):
            add(
                issues,
                "formal-progress.not-lean-project",
                progress_path,
                "PROGRESS.md must belong to a pinned Lean project",
                root,
            )
        for heading in FORMAL_PROGRESS_HEADINGS:
            if heading not in text:
                add(
                    issues,
                    "formal-progress.missing-heading",
                    progress_path,
                    f"progress record lacks required heading {heading!r}",
                    root,
                )
        start_count = text.count(FORMAL_PROGRESS_AUTO_START)
        end_count = text.count(FORMAL_PROGRESS_AUTO_END)
        if (
            start_count != 1
            or end_count != 1
            or text.find(FORMAL_PROGRESS_AUTO_START) > text.find(FORMAL_PROGRESS_AUTO_END)
        ):
            add(
                issues,
                "formal-progress.invalid-auto-block",
                progress_path,
                "progress record requires one ordered automated snapshot block",
                root,
            )
        updated = re.search(
            r"(?m)^Updated:\s+(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} [+-]\d{4})\s*$",
            text,
        )
        if not updated:
            add(
                issues,
                "formal-progress.invalid-updated",
                progress_path,
                "Updated must contain a generated timestamp with numeric timezone",
                root,
            )
        state_match = re.search(r"(?m)^Project state:\s+(\S+)\s*$", text)
        if not state_match or state_match.group(1) not in FORMAL_PROGRESS_STATES:
            add(
                issues,
                "formal-progress.invalid-state",
                progress_path,
                "Project state must name an allowed active formalization state",
                root,
            )
        target_match = re.search(r"(?m)^Canonical target:\s+`?([^`\n]+)`?\s*$", text)
        if not target_match or target_match.group(1).strip().startswith("<"):
            add(
                issues,
                "formal-progress.invalid-target",
                progress_path,
                "Canonical target must identify the actual thread claim or exact target",
                root,
            )
        if "- Placeholders detected:" not in text:
            add(
                issues,
                "formal-progress.missing-snapshot",
                progress_path,
                "run tools/lean_progress.py to generate the automated snapshot",
                root,
            )


def local_markdown_links(root: Path) -> list[tuple[Path, str]]:
    links: list[tuple[Path, str]] = []
    ignored = GENERATED_DIRS | {".research-scratch", "__pycache__"}
    paths = []
    for directory, dirs, names in os.walk(root):
        folder = Path(directory)
        if folder in (root / "references", root / "data"):
            dirs.clear()
            names = [name for name in names if name == "README.md"]
        else:
            dirs[:] = [name for name in dirs if name not in ignored]
            if folder.parent == root and re.fullmatch(r"paper[1-9]\d*", folder.name):
                dirs[:] = [name for name in dirs if name not in KICHO_OUTPUT_DIRS]
        paths.extend(folder / name for name in names
                     if name.endswith(".md") and name != "vocabulary-report.md")
    for path in sorted(paths):
        text = without_fenced_code(path.read_text(encoding="utf-8"))
        for target in re.findall(r"\[[^\]]*\]\(([^)]+)\)", text):
            if target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            target_path = target.split("#", 1)[0]
            if target_path and "<" not in target_path:
                links.append((path, target_path))
    return links


def lint_claim(
    claim: Claim,
    claims_by_key: dict[str, Claim],
    formal_projects: dict[Path, set[str]],
    issues: list[Issue],
    root: Path,
) -> None:
    if claim.status not in EVIDENCE_STATUSES:
        add(
            issues,
            "claim.invalid-status",
            claim.path,
            f"{claim.key} has invalid or missing status: {claim.status!r}",
            root,
        )
    if claim.work_state is not None and claim.work_state not in WORK_STATES:
        add(
            issues,
            "claim.invalid-work-state",
            claim.path,
            f"{claim.key} has invalid work state: {claim.work_state!r}",
            root,
        )
    if not claim.statement:
        add(
            issues,
            "claim.missing-statement",
            claim.path,
            f"{claim.key} has no exact statement",
            root,
        )
    if claim.dependencies_raw is None:
        add(
            issues,
            "claim.missing-dependencies",
            claim.path,
            f"{claim.key} must declare dependencies or 'none'",
            root,
        )
    elif claim.dependencies_raw.strip() != "none" and not claim.dependency_keys:
        add(
            issues,
            "claim.unparseable-dependencies",
            claim.path,
            f"{claim.key} dependencies must use <thread>:<claim-id> or 'none'",
            root,
        )
    evidence_required = bool(
        claim.status
        and (
            claim.status.startswith("proved/")
            or claim.status
            in {"verified-formally", "verified-computationally", "refuted"}
        )
    )
    if evidence_required and not claim.evidence_links:
        add(
            issues,
            "claim.missing-evidence",
            claim.path,
            f"{claim.key} requires at least one local evidence link",
            root,
        )
    for dependency in claim.dependency_keys:
        depended_on = claims_by_key.get(dependency)
        if depended_on is None:
            add(
                issues,
                "claim.unknown-dependency",
                claim.path,
                f"{claim.key} depends on unknown claim {dependency}",
                root,
            )
            continue
        if claim.status and (
            claim.status.startswith("proved/") or claim.status == "verified-formally"
        ) and depended_on.status in {
            "open",
            "unverified",
            "refuted",
            "disputed",
            "parked",
            "verified-computationally",
        }:
            add(
                issues,
                "claim.unsound-dependency",
                claim.path,
                f"{claim.key} is established but depends on {dependency} with status {depended_on.status}",
                root,
            )
    if claim.status == "verified-formally":
        complete_record = False
        for target in claim.evidence_links:
            evidence_path = (claim.path.parent / target.split("#", 1)[0]).resolve()
            if not evidence_path.is_file():
                continue
            evidence_text = evidence_path.read_text(encoding="utf-8")
            has_headings = all(
                heading in evidence_text for heading in FORMAL_RECORD_HEADINGS
            )
            has_alignment_pass = bool(
                re.search(r"(?m)^Verdict:\s*pass\s*$", evidence_text)
            )
            theorem = formal_record_field(evidence_text, "Theorem")
            project_target = formal_project_target(evidence_text)
            project = (
                (evidence_path.parent / project_target).resolve()
                if project_target
                else None
            )
            manifest_matches = bool(
                theorem
                and project is not None
                and theorem in formal_projects.get(project, set())
            )
            if has_headings and has_alignment_pass and manifest_matches:
                complete_record = True
                break
        if claim.evidence_links and not complete_record:
            add(
                issues,
                "claim.incomplete-formal-record",
                claim.path,
                f"evidence for {claim.key} lacks the required formal verification record",
                root,
            )
    if claim.status == "proved/literature":
        has_locator = False
        for target in claim.evidence_links:
            evidence_path = (claim.path.parent / target.split("#", 1)[0]).resolve()
            if evidence_path.exists() and "## Checkable locator" in evidence_path.read_text(
                encoding="utf-8"
            ):
                has_locator = True
        if claim.evidence_links and not has_locator:
            add(
                issues,
                "claim.missing-literature-locator",
                claim.path,
                f"evidence for {claim.key} has no '## Checkable locator'",
                root,
            )


def lint_dependency_cycles(claims: dict[str, Claim], issues: list[Issue], root: Path) -> None:
    """Iterative DFS, including cross-thread and self dependencies."""
    finished: set[str] = set()
    for start in sorted(claims):
        if start in finished:
            continue
        path = [start]
        active = {start: 0}
        stack = [iter(sorted(set(claims[start].dependency_keys)))]
        while stack:
            target = next(stack[-1], None)
            if target is None:
                finished.add(path[-1])
                del active[path.pop()]
                stack.pop()
            elif target in active:
                cycle = path[active[target]:] + [target]
                add(issues, "claim.dependency-cycle", claims[path[-1]].path,
                    "proof dependency cycle: " + " -> ".join(cycle), root)
            elif target in claims and target not in finished:
                active[target] = len(path)
                path.append(target)
                stack.append(iter(sorted(set(claims[target].dependency_keys))))


def lint_review_record(root: Path, source: Path, reference: str | None, kind: str,
                       key: str, claims: dict[str, Claim], issues: list[Issue],
                       paper: str | None = None) -> None:
    code = "claim.owner-check" if kind == "owner" else f"paper.{kind}-review"
    problems = []
    if not reference:
        problems.append(f"missing {kind} review record")
    else:
        match = re.fullmatch(r"\[[^\]]+\]\(([^)]+)\)", reference.strip())
        if not match:
            problems.append("review reference must be one local Markdown link to a YAML record")
        else:
            try:
                path = local_file(root, source.parent, match.group(1))
                record = yaml.safe_load(path.read_text(encoding="utf-8"))
                problems.extend(record_problems(root, path, record, kind, key, claims, paper))
            except (OSError, ValueError, yaml.YAMLError) as error:
                problems.append(str(error))
    if problems:
        issues.append(Issue(code, str(source.relative_to(root)),
                            f"{key}: " + "; ".join(problems), "warning"))


def lint_repository(root: Path, strict: bool = False) -> list[Issue]:
    root = root.resolve()
    issues: list[Issue] = []
    formal_projects = lint_formalization_manifests(root, issues, strict=strict)
    lint_formalization_progress(root, issues)
    index_path = root / "threads" / "INDEX.md"
    if not index_path.exists():
        add(issues, "repository.missing-index", index_path, "threads/INDEX.md is required", root)

    threads = discover_threads(root)
    index = parse_index(root)
    claims: list[Claim] = []
    for thread in threads:
        if thread.status not in THREAD_STATUSES:
            add(
                issues,
                "thread.invalid-status",
                thread.path / "LEDGER.md",
                f"{thread.slug} has invalid or missing status: {thread.status!r}",
                root,
            )
        if thread.mode not in RESEARCH_MODES:
            add(
                issues,
                "thread.invalid-mode",
                thread.path / "LEDGER.md",
                f"{thread.slug} has invalid or missing active mode: {thread.mode!r}",
                root,
            )
        if thread.slug not in index:
            add(
                issues,
                "thread.missing-from-index",
                thread.path / "LEDGER.md",
                f"{thread.slug} is not listed in threads/INDEX.md",
                root,
            )
        elif index[thread.slug] != thread.status:
            add(
                issues,
                "thread.index-status-mismatch",
                index_path,
                f"{thread.slug} is {index[thread.slug]!r} in INDEX but {thread.status!r} in LEDGER",
                root,
            )
        if thread.claim_catalog and thread.claim_catalog != "inline":
            catalog = thread.path / thread.claim_catalog
            if not catalog.exists():
                add(
                    issues,
                    "thread.missing-claim-catalog",
                    thread.path / "LEDGER.md",
                    f"claim catalog does not exist: {thread.claim_catalog}",
                    root,
                )
            else:
                claims.extend(parse_claims(catalog, thread.slug))

    known_threads = {thread.slug for thread in threads}
    for slug in index:
        if slug not in known_threads:
            add(
                issues,
                "thread.index-target-missing",
                index_path,
                f"INDEX lists {slug}, but its LEDGER.md was not found",
                root,
            )

    claims_by_key: dict[str, Claim] = {}
    for claim in claims:
        if claim.key in claims_by_key:
            add(
                issues,
                "claim.duplicate-id",
                claim.path,
                f"duplicate claim identifier: {claim.key}",
                root,
            )
        else:
            claims_by_key[claim.key] = claim
    for claim in claims:
        lint_claim(claim, claims_by_key, formal_projects, issues, root)
        if claim.status == "proved/owner-checked":
            lint_review_record(root, claim.path, field_value(claim.block, "Owner check"),
                               "owner", claim.key, claims_by_key, issues)
    lint_dependency_cycles(claims_by_key, issues, root)

    paper_directories: list[Path] = []
    for candidate in sorted(root.glob("paper*")):
        if not candidate.is_dir():
            continue
        if not re.fullmatch(r"paper[1-9]\d*", candidate.name):
            add(
                issues,
                "paper.invalid-directory-name",
                candidate,
                "paper directories must be named paperN with a positive, non-zero-padded integer",
                root,
            )
            continue
        paper_directories.append(candidate)

    if paper_directories:
        paper_index_path = root / "PAPERS.md"
        if not paper_index_path.is_file():
            add(
                issues,
                "paper.missing-index",
                paper_index_path,
                "numbered paper directories require PAPERS.md",
                root,
            )
        else:
            paper_index = paper_index_path.read_text(encoding="utf-8")
            indexed_papers = set(
                re.findall(r"\]\((paper[1-9]\d*)/README\.md\)", paper_index)
            )
            for paper_directory in paper_directories:
                if paper_directory.name not in indexed_papers:
                    add(
                        issues,
                        "paper.unindexed-directory",
                        paper_directory,
                        f"{paper_directory.name} is not linked from PAPERS.md",
                        root,
                    )

    for paper_directory in paper_directories:
        paper_path = paper_directory / "CLAIMS.md"
        if not paper_path.is_file():
            add(
                issues,
                "paper.missing-claim-map",
                paper_directory,
                "paper directory lacks CLAIMS.md",
                root,
            )
            continue
        mappings = parse_paper_claims(paper_path)
        paper = paper_directory.name
        try:
            required = writing_compliance.inputs.requires_record(root, paper, bool(mappings))
            problems = writing_compliance.check(root, paper) if required else []
        except (OSError, RuntimeError, ValueError, KeyError, TypeError, yaml.YAMLError) as error:
            problems = [str(error)]
        if problems:
            issues.append(Issue("paper.writing-compliance", f"{paper}/{writing_compliance.RECEIPT}",
                                "; ".join(problems), "warning"))
        if strict:
            for path, message in claim_label_problems(root, paper_directory, {m.theorem_label for m in mappings}):
                add(issues, "paper.claim-label-coverage", path, message, root)
        for mapping in mappings:
            if not mapping.canonical_claim or mapping.canonical_claim not in claims_by_key:
                add(
                    issues,
                    "paper.unknown-claim",
                    mapping.path,
                    f"{mapping.theorem_label} maps to unknown claim {mapping.canonical_claim!r}",
                    root,
                )
                continue
            canonical = claims_by_key[mapping.canonical_claim]
            for kind, reference in (("proof", mapping.proof_review),
                                    ("writing", mapping.writing_review)):
                lint_review_record(root, mapping.path, reference, kind, canonical.key,
                                   claims_by_key, issues, paper_directory.name)
            if canonical.status not in {"proved/agent", "proved/owner-checked",
                                        "proved/literature", "verified-formally"}:
                issues.append(Issue("paper.unready-claim", str(mapping.path.relative_to(root)),
                                    f"{mapping.theorem_label}: {canonical.key} is not certified "
                                    "for a load-bearing manuscript claim", "warning"))
            if mapping.evidence_status != canonical.status:
                add(
                    issues,
                    "paper.status-mismatch",
                    mapping.path,
                    f"{mapping.theorem_label} records {mapping.evidence_status!r}, "
                    f"but {canonical.key} is {canonical.status!r}",
                    root,
                )
            if not mapping.last_checked or not re.fullmatch(
                r"\d{4}-\d{2}-\d{2}", mapping.last_checked
            ):
                add(
                    issues,
                    "paper.invalid-last-checked",
                    mapping.path,
                    f"{mapping.theorem_label} needs Last checked in YYYY-MM-DD form",
                    root,
                )

    for source, target in local_markdown_links(root):
        resolved = (source.parent / target).resolve()
        if not resolved.exists():
            add(
                issues,
                "markdown.broken-link",
                source,
                f"local link does not resolve: {target}",
                root,
            )
    if strict:
        issues = [replace(issue, severity="error") if issue.severity == "warning" else issue
                  for issue in issues]
    return sorted(issues, key=lambda issue: (issue.path, issue.code, issue.message))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate durable research records.")
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--json", action="store_true", dest="as_json")
    parser.add_argument("--strict", action="store_true",
                        help="check manuscript label coverage, elaborate listed Lean sources, and require current reviews")
    args = parser.parse_args(argv)
    issues = lint_repository(args.root, strict=args.strict)
    errors = sum(issue.severity == "error" for issue in issues)
    warnings = len(issues) - errors
    if args.as_json:
        print(json.dumps({"status": "error" if errors else "warning" if warnings else "ok",
                          "issues": [asdict(issue) for issue in issues]}, indent=2))
    elif issues:
        for issue in issues:
            print(f"{issue.severity.upper()} [{issue.code}] {issue.path}: {issue.message}")
        print(f"\n{errors} error(s), {warnings} warning(s).")
    else:
        print("Research records are consistent.")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
