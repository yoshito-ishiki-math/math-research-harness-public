"""Read-only review snapshots. Fingerprints identify inputs, never certify them."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from datetime import date
from pathlib import Path

import yaml

try:
    from tools.research_records import Claim, discover_threads, parse_claims
except ModuleNotFoundError:
    from research_records import Claim, discover_threads, parse_claims


def local_file(root: Path, base: Path, target: str) -> Path:
    path = (base / target.split("#", 1)[0]).resolve()
    if not path.is_relative_to(root.resolve()) or not path.is_file():
        raise ValueError(f"not a repository file: {target}")
    return path


def file_digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def claim_digest(root: Path, key: str, claims: dict[str, Claim]) -> str:
    """Include exact statements, statuses, dependencies and linked evidence bytes.

    The iterative closure terminates even on cycles; lint rejects the cycles.
    Review links themselves are excluded to avoid self-referential hashes.
    """
    pending = [key]
    visited: dict[str, dict] = {}
    while pending:
        current = pending.pop()
        if current in visited:
            continue
        if current not in claims:
            raise ValueError(f"unknown claim: {current}")
        claim = claims[current]
        evidence = {}
        for target in claim.evidence_links:
            path = local_file(root, claim.path.parent, target)
            evidence[target] = file_digest(path)
        visited[current] = {
            "statement": claim.statement,
            "status": claim.status,
            "dependencies": sorted(claim.dependency_keys),
            "evidence": evidence,
        }
        pending.extend(claim.dependency_keys)
    content = json.dumps(visited, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(content).hexdigest()


SOURCE_SUFFIXES = {".tex", ".bib", ".sty", ".cls", ".bst", ".bbx", ".cbx", ".def", ".ltx"}
GENERATED_DIRS = {"build", "dist", ".git", ".lake", ".venv", ".uv-cache"}
KICHO_OUTPUT_DIRS = {"archives", "submission"}


def manuscript_files(root: Path, paper: str) -> dict[str, str]:
    if not re.fullmatch(r"paper[1-9]\d*", paper):
        raise ValueError(f"invalid paper directory: {paper}")
    directory = (root / paper).resolve()
    if not directory.is_relative_to(root.resolve()) or not directory.is_dir():
        raise ValueError(f"missing or external paper directory: {paper}")
    files = {}
    for parent, dirs, names in os.walk(directory):
        folder = Path(parent)
        ignored = GENERATED_DIRS | KICHO_OUTPUT_DIRS if folder == directory else GENERATED_DIRS
        dirs[:] = sorted(name for name in dirs if name not in ignored)
        for name in dirs:
            if (folder / name).is_symlink():
                raise ValueError(f"review scope contains a directory symlink: {folder / name}")
        for name in sorted(names):
            path = folder / name
            if path.suffix.lower() in SOURCE_SUFFIXES or name == ".latexmkrc":
                relative = path.relative_to(directory)
                resolved = local_file(root, directory, str(relative))
                files[f"{paper}/{relative.as_posix()}"] = file_digest(resolved)
    if not files:
        raise ValueError(f"no manuscript sources in {paper}")
    return files


def build_snapshot(root: Path, claims: dict[str, Claim], keys: list[str], kind: str,
                   paper: str | None = None, extra_files: list[str] | None = None) -> dict:
    root = root.resolve()
    record = {
        "version": 1,
        "kind": kind,
        "date": None,
        "reviewer": None,
        "mode": "owner" if kind == "owner" else "single-context",
        "verdict": "pending",
        "provenance": None,
        "claims": {key: claim_digest(root, key, claims) for key in sorted(set(keys))},
    }
    if paper is not None:
        record["paper"] = paper
        record["files"] = manuscript_files(root, paper)
    if extra_files:
        record["extra_files"] = {
            target: file_digest(local_file(root, root, target)) for target in extra_files
        }
    return record


def record_problems(root: Path, record_path: Path, record: object, kind: str,
                    key: str, claims: dict[str, Claim], paper: str | None = None) -> list[str]:
    if not isinstance(record, dict):
        return ["record must be a YAML mapping"]
    problems = []
    if type(record.get("version")) is not int or record["version"] != 1:
        problems.append("version must be 1")
    if record.get("kind") != kind:
        problems.append(f"kind must be {kind}")
    if record.get("verdict") != "pass":
        problems.append("verdict is not pass")
    try:
        date_text = str(record.get("date"))
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date_text):
            raise ValueError("non-ISO date")
        date.fromisoformat(date_text)
    except ValueError:
        problems.append("date must be a real ISO calendar date")
    reviewer = record.get("reviewer")
    if not isinstance(reviewer, str) or not reviewer.strip():
        problems.append("reviewer is required")
    modes = {"owner"} if kind == "owner" else {"single-context", "independent"}
    if record.get("mode") not in modes:
        problems.append("mode does not match review kind")
    provenance = record.get("provenance")
    if not isinstance(provenance, str) or not provenance.strip():
        problems.append("provenance must locate the actual confirmation or review report")
    elif not re.match(r"https?://[^/\s]+(?:/[^\s]*)?$", provenance):
        try:
            source = local_file(root, record_path.parent, provenance)
            if source == record_path.resolve():
                problems.append("provenance must not refer to the snapshot itself")
        except ValueError as error:
            problems.append(str(error))
    recorded_claims = record.get("claims")
    try:
        current = claim_digest(root, key, claims)
        if not isinstance(recorded_claims, dict) or recorded_claims.get(key) != current:
            problems.append(f"claim or dependency evidence changed or was not recorded: {key}")
    except (ValueError, OSError) as error:
        problems.append(str(error))
    if paper is not None and record.get("paper") != paper:
        problems.append(f"paper must be {paper}")
    reviewed_paper = paper if paper is not None else record.get("paper")
    if reviewed_paper is not None:
        try:
            if not isinstance(reviewed_paper, str):
                raise ValueError("paper must be a directory name")
            if record.get("files") != manuscript_files(root, reviewed_paper):
                problems.append("manuscript source set or contents changed or were not recorded")
        except (ValueError, OSError) as error:
            problems.append(str(error))
    elif "files" in record:
        problems.append("a manuscript files snapshot requires a paper")
    extra_files = record.get("extra_files", {})
    if not isinstance(extra_files, dict):
        problems.append("extra_files must be a mapping")
    else:
        for target, digest in extra_files.items():
            try:
                if not isinstance(target, str):
                    raise ValueError("extra file path must be text")
                if file_digest(local_file(root, root, target)) != digest:
                    problems.append(f"extra review input changed: {target}")
            except (ValueError, OSError) as error:
                problems.append(str(error))
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Print a pending review snapshot; does not approve or write records.")
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--claim", action="append", required=True)
    parser.add_argument("--kind", choices=["owner", "proof", "writing"], required=True)
    parser.add_argument("--paper")
    parser.add_argument("--extra-file", action="append", default=[])
    args = parser.parse_args(argv)
    root = args.root.resolve()
    try:
        claims = {}
        for thread in discover_threads(root):
            if thread.claim_catalog and thread.claim_catalog != "inline":
                for claim in parse_claims(thread.path / thread.claim_catalog, thread.slug):
                    if claim.key in claims:
                        raise ValueError(f"duplicate claim: {claim.key}")
                    claims[claim.key] = claim
        if args.kind != "owner" and not args.paper:
            raise ValueError("proof/writing snapshots require --paper")
        record = build_snapshot(root, claims, args.claim, args.kind, args.paper, args.extra_file)
        print(yaml.safe_dump(record, sort_keys=False, allow_unicode=True), end="")
    except (ValueError, OSError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
