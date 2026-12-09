"""Read the public harness's local writing policy, skills and literal TeX inputs."""
from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path

import yaml

try:
    from tools.manuscript_labels import COMMAND, tex_text
    from tools.review_snapshot import file_digest, local_file, manuscript_files
except ModuleNotFoundError:
    from manuscript_labels import COMMAND, tex_text
    from review_snapshot import file_digest, local_file, manuscript_files


ROUTES = {"ja": ("write-japanese-math", "check-japanese-math-compliance"),
          "en": ("write-research-paper", "check-research-paper-compliance")}
RECEIPT = "reviews/writing-compliance.json"
# Only the shipped, unmapped sample is exempt. Editing any of its sources ends the exemption.
SAMPLE_INPUTS = "c235ab564c52d15b3f3f3b79bbb875052091e0204b54e8faa96fcf8c56ae66ec"


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def paper_directory(root: Path, paper: str) -> Path:
    path = root / paper
    if not re.fullmatch(r"paper[1-9]\d*", paper) or path.is_symlink() or not path.is_dir():
        raise ValueError(f"invalid manuscript directory: {paper}")
    return path


def requires_record(root: Path, paper: str, mapped: bool) -> bool:
    directory = paper_directory(root, paper)
    for name in ("WRITING.yaml", RECEIPT):
        if (directory / name).exists() or (directory / name).is_symlink():
            return True
    config = root / "WRITING.yaml"
    if not (config.exists() or config.is_symlink()):
        return False  # Legacy projects opt in by adding a policy.
    return mapped or paper != "paper1" or fingerprint(manuscript_files(root, paper)) != SAMPLE_INPUTS


class PolicyLoader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        result = super().construct_mapping(node, deep)
        if len(result) != len(node.value):
            raise ValueError("duplicate writing policy field")
        return result


def policy(root: Path, directory: Path, files: dict) -> dict:
    options = {"language": "en", "example_vocabulary": False, "writing_files": []}
    for path in (root / "WRITING.yaml", directory / "WRITING.yaml"):
        if not path.exists() and not path.is_symlink():
            continue
        name = path.relative_to(root).as_posix()
        path = local_file(root, root, name)
        files[name] = file_digest(path)
        data = yaml.load(path.read_text(encoding="utf-8"), Loader=PolicyLoader)
        if not isinstance(data, dict) or not data.keys() <= options.keys():
            raise ValueError(f"invalid writing policy fields in {name}")
        if data.get("language", "en") not in ROUTES or type(data.get("example_vocabulary", False)) is not bool:
            raise ValueError(f"expected language en/ja and boolean example_vocabulary in {name}")
        extra = data.pop("writing_files", [])
        if not isinstance(extra, list) or not all(isinstance(item, str) and item
                and not Path(item).is_absolute() and ".." not in Path(item).parts
                and "#" not in item for item in extra):
            raise ValueError(f"expected repository-relative writing_files in {name}")
        options["writing_files"].extend(extra)
        options.update(data)
    return options


def skill_snapshot(language: str) -> tuple[Path, dict]:
    """Select a single installation. Store hashes only, never machine-local paths."""
    writer, checker = ROUTES[language]
    override = os.environ.get(f"MATH_WRITING_SKILLS_{language.upper()}") or os.environ.get("MATH_WRITING_SKILLS")
    roots = ([Path(override).expanduser()] if override else
             [Path.home() / base / "skills" for base in (".agents", ".codex", ".claude")])
    base = next((p for p in roots if all((p / name / "SKILL.md").is_file()
                                       for name in (writer, checker))), None)
    if not base:
        raise ValueError(f"install {writer} and {checker} together or set MATH_WRITING_SKILLS")
    skills = {}
    for name in (writer, checker):
        directory = (base / name).resolve()
        criteria = {}
        for path in directory.rglob("*"):
            if path.is_symlink():
                raise ValueError(f"unexpected link within {name}")
            if not path.is_file() or path.suffix.lower() not in {".md", ".yaml", ".yml"}:
                continue
            relative = path.relative_to(directory).as_posix()
            if relative == "references/validation.md":  # command syntax, not a writing rule
                continue
            criteria[relative] = file_digest(path)
        skills[name] = fingerprint(criteria)
    return base / writer / "references/mandatory-rules.md", skills


def local_criteria(root: Path, directory: Path, options: dict, files: dict) -> list[str]:
    names = []
    for filename in ("STYLE.md", "STYLE.local.md", "WRITING-PHILOSOPHY.md",
                     "PAPER-WORKFLOW.md", "PAPER-WRITING.md"):
        path = root / "docs" / filename
        if path.exists() or path.is_symlink():
            names.append("docs/" + filename)
    for filename in ("STYLE.md", "AUTHOR-PROOF-DECISIONS.md"):
        path = directory / filename
        if path.exists() or path.is_symlink():
            names.append(directory.name + "/" + filename)
    for name in dict.fromkeys([*names, *options["writing_files"]]):
        files[name] = file_digest(local_file(root, root, name))
        if name not in names:
            names.append(name)
    profile = os.environ.get("MATH_WRITING_PROFILE")
    if profile:
        files["<external profile>"] = file_digest(Path(profile).expanduser())
        names.append("<external profile>")
    return names


def discover_sources(root: Path, directory: Path, files: dict) -> dict:
    """Mirror the claim-label reader's literal input order. Never execute TeX."""
    texts, includes, unresolved = {}, {}, []
    active = set()
    include_only = None
    suffixes = {"usepackage": ".sty", "RequirePackage": ".sty", "documentclass": ".cls"}
    input_start = re.compile(r"\\(?:includeonly|input|include|subfile)(?![A-Za-z@])")

    def visit(source: Path):
        nonlocal include_only
        name = source.relative_to(root).as_posix()
        if source in active:
            raise ValueError(f"cyclic manuscript input: {name}")
        if name in texts:
            return name
        active.add(source)
        files[name] = file_digest(source)
        text = tex_text(source)
        includes[name] = []
        seen = set()

        def fail(offset):
            unresolved.append(f"{name}:{text.count(chr(10), 0, offset) + 1}")

        for token in COMMAND.finditer(text):
            command = token["command"]
            value = (token["argument"] or token["bare"] or "").strip()
            if token["stop"] or (command == "end" and value == "document"):
                text = text[:token.start()]
                break
            if command not in {*suffixes, "input", "include", "includeonly", "subfile"}:
                continue
            seen.add(token.start())
            if command == "includeonly":
                if "\\" in value or "#" in value:
                    fail(token.start())
                include_only = {part.strip().removesuffix(".tex") for part in value.split(",")}
                continue
            package = command in suffixes
            for part in (value.split(",") if package else [value]):
                part = part.strip()
                if not part or "\\" in part or "#" in part or Path(part).is_absolute():
                    fail(token.start())
                    continue
                if command == "include" and include_only is not None and part.removesuffix(".tex") not in include_only:
                    continue
                filename = Path(part if Path(part).suffix else part + suffixes.get(command, ".tex"))
                for base in (directory, source.parent):
                    target = (base / filename).resolve()
                    if not target.is_relative_to(root):
                        fail(token.start())
                        break
                    if target.is_file():
                        includes[name].append((token.start(), visit(target), package))
                        break
                else:
                    if not package or "/" in part:
                        fail(token.start())
        for token in input_start.finditer(text):
            if token.start() not in seen:
                fail(token.start())
        texts[name] = text
        active.remove(source)
        return name

    main = local_file(root, directory, "main.tex")
    if not main.is_relative_to(directory):
        raise ValueError("main.tex must be inside the selected paper")
    return {"main": visit(main), "texts": texts, "includes": includes,
            "unresolved": sorted(set(unresolved))}
