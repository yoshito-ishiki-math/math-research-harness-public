"""Prepare and verify writer-side checks for a numbered manuscript. Read-only."""
from __future__ import annotations

import argparse
import json
import re
from datetime import date
from pathlib import Path

import yaml

try:
    from tools import writing_inputs as inputs
    from tools.writing_scan import scan
except ModuleNotFoundError:
    import writing_inputs as inputs
    from writing_scan import scan

fingerprint = inputs.fingerprint
ROUTES = inputs.ROUTES
RECEIPT = inputs.RECEIPT
PASSES = ("scope", "structure", "proof", "style", "notation", "sources", "layout", "regression")


def rule_list(path):
    """Each bullet in the writer's mandatory list is a separate decision."""
    rules = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.startswith("- "):
            continue
        m = re.fullmatch(r"- \*\*([a-z]+\.[a-z][a-z-]*)\*\* (.+)", line)
        if not m or m[1] in rules:
            raise ValueError(f"malformed or duplicate rule in {path}: {line}")
        rules[m[1]] = m[2]
    if ({key.split(".")[0] for key in rules} != set(PASSES)
            or not {"scope.local", "regression.uses"}.issubset(rules)):
        raise ValueError(f"incomplete compliance passes: {path}")
    return rules


def focus_ranges(sources, targets):
    ranges = {}
    for target in targets:
        m = re.fullmatch(r"([^:]+)(?::([1-9]\d*)-([1-9]\d*))?", target)
        if not m or m[1] not in sources:
            raise ValueError(f"expected a reachable source or source:first-last: {target}")
        lines = sources[m[1]]
        start, end = (int(m[2]), int(m[3])) if m[2] else (1, lines)
        if not 1 <= start <= end <= lines:
            raise ValueError(f"invalid lines in {target}")
        ranges.setdefault(m[1], []).append([start, end])
    return ranges


def build_template(root: Path, paper: str, targets) -> dict:
    directory = inputs.paper_directory(root, paper)
    files = inputs.manuscript_files(root, paper)
    options = inputs.policy(root, directory, files)
    language = options["language"]
    mandatory, skills = inputs.skill_snapshot(language)
    checklist = rule_list(mandatory)
    local = inputs.local_criteria(root, directory, options, files)
    discovery = inputs.discover_sources(root, directory, files)
    sources = {name: max(1, len(text.splitlines())) for name, text in sorted(discovery["texts"].items())}
    focus = focus_ranges(sources, targets)
    candidates = scan(discovery, language, focus, options["example_vocabulary"])
    identity = {"main": discovery["main"], "files": files, "skills": skills, "language": language,
                "scope": focus, "candidates": candidates}
    return {"version": 1, "paper": paper, "language": language, "scope": focus or "whole",
            "inputs_sha256": fingerprint(identity), "sources": sources, "local": local,
            "skills": skills,
            "unresolved": discovery["unresolved"],
            "reviewer": "", "date": "",
            "checks": {key: {"rule": rule, "status": "pending", "evidence": ""}
                       for key, rule in checklist.items()},
            "candidates": {key: {"match": match, "status": "pending", "evidence": ""}
                           for key, match in candidates.items()}}


def template(root: Path, paper: str, targets=()) -> dict:
    root = root.resolve()
    result = build_template(root, paper, targets)
    if result != build_template(root, paper, targets):
        raise ValueError("writing inputs changed during the check")
    return result


def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"duplicate key in compliance record: {key}")
        obj[key] = value
    return obj


def filled(value):
    return isinstance(value, str) and value.strip().lower() not in {
        "", "-", "...", "todo", "pending", "ok", "pass", "n/a", "checked", "未確認", "確認済み"}


# Strip all locators, including repeated ones, before checking for a reason.
# This is a structural check. Only a reader can judge the substance.
LOCATOR = re.compile(r"(?:[\w./~+-]+):[1-9]\d*(?::\d+)?(?:[-–]\d+)?")
BOILERPLATE = re.compile(
    r"(?<![a-z])(?:ok|pass|done|checked|verified|reviewed|pending|todo|n/?a|no issues?|"
    r"false[- ]positive|exception|and|or)(?![a-z])|"
    r"確認(?:済み?|しました|した)?|未確認|点検済み?|問題なし|該当なし|対象外|なし|"
    r"(?<!\w)(?:と|及び|および|ならびに)(?!\w)",
    re.I,
)


def explained(evidence):
    if not filled(evidence):
        return False
    detail = BOILERPLATE.sub(" ", LOCATOR.sub(" ", evidence))
    return bool(re.search(r"[^\W\d_]", detail))


def located(evidence, expected):
    """A checked rule needs a concrete, in-scope source anchor and an explanation."""
    if not explained(evidence):
        return False
    for path, lines in expected["sources"].items():
        scope = expected["scope"]
        ranges = [[1, lines]] if scope == "whole" else scope.get(path, [])
        if not ranges or path not in evidence:
            continue
        for match in re.finditer(r"(?<![a-zA-Z0-9_./-])" + re.escape(path) + r":([1-9]\d*)(?!\d)", evidence):
            if any(a <= int(match[1]) <= b for a, b in ranges):
                return True
    return False


def problems(expected, record):
    """Check coverage and input identity. Only the writer can judge the evidence."""
    if not isinstance(record, dict) or set(record) != set(expected):
        return ["invalid record fields"]
    errors = []
    for key, value in expected.items():
        if key not in ("reviewer", "date", "checks", "candidates") and fingerprint(record[key]) != fingerprint(value):
            errors.append(f"stale or mismatched {key}")
    if expected["unresolved"]:
        errors.append("unresolved manuscript inputs")
    if not filled(record["reviewer"]):
        errors.append("missing reviewer")
    try:
        if date.fromisoformat(record["date"]).isoformat() != record["date"]:
            raise ValueError()
    except (ValueError, TypeError):
        errors.append("expected review date YYYY-MM-DD")
    for group, field in (("checks", "rule"), ("candidates", "match")):
        items = record[group]
        if not isinstance(items, dict) or set(items) != set(expected[group]):
            errors.append(f"missing or unexpected {group}")
            continue
        for key, original in expected[group].items():
            item = items[key]
            choices = ("exception", "false-positive") if group == "candidates" else ("checked", "exception", "n/a")
            if key in ("scope.local", "regression.uses"):
                choices = ("checked",)
            if (not isinstance(item, dict) or set(item) != set(original) or item[field] != original[field]
                    or item["status"] not in choices or not explained(item["evidence"])):
                errors.append(f"unresolved or invalid {key}")
            elif group == "checks" and item["status"] == "checked" and not located(item["evidence"], expected):
                errors.append(f"{key} needs a source:line in the selected scope and an explanation")
    return errors


def check(root: Path, paper: str, path: Path | None = None, targets=()) -> list[str]:
    root = root.resolve()
    directory = inputs.paper_directory(root, paper)
    canonical = directory / RECEIPT
    if path is None:
        if targets:
            raise ValueError("a focused check needs its own temporary record")
        path = canonical
        if path.resolve() != path:
            raise ValueError("external compliance record")
    if targets and path.resolve() == canonical.resolve():
        raise ValueError("a focused check needs its own temporary record")
    if not path.is_file():
        return [f"missing {path.relative_to(root) if path.is_relative_to(root) else path}"]
    record = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
    return problems(template(root, paper, targets), record)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--paper", required=True)
    parser.add_argument("--focus", action="append", default=[], metavar="PATH[:FIRST-LAST]",
                        help="Repeat for active paths relative to the harness. Include affected uses.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--template", action="store_true", help="Print a pending JSON record to stdout.")
    mode.add_argument("--check", nargs="?", const="", metavar="FILE",
                      help=f"Recompute and verify FILE (default {RECEIPT} in the paper).")
    args = parser.parse_args(argv)
    try:
        if args.check is not None:
            errors = check(args.root, args.paper, Path(args.check) if args.check else None, args.focus)
            print(json.dumps({"paper": args.paper, "scope": args.focus or "whole",
                              "record": "incomplete" if errors else "consistent", "problems": errors},
                             ensure_ascii=False, indent=2))
            return int(bool(errors))
        report = template(args.root, args.paper, args.focus)
        if args.template:
            print(json.dumps(report, ensure_ascii=False, indent=2))
        else:
            print(f"{args.paper} ({report['language']}) {report['scope']} — writer check pending")
            print("Local rules:", *report["local"])
            for name, digest in report["skills"].items():
                print(name, digest)
            for key, item in report["checks"].items():
                print(key, item["rule"])
            for key, item in report["candidates"].items():
                print(key, item["match"])
            for issue in report["unresolved"]:
                print("Unresolved:", issue)
            print(f"{len(report['checks'])} manual checks, {len(report['candidates'])} candidates. No verdict.")
        return int(bool(report["unresolved"]))
    except (RuntimeError, OSError, ValueError, KeyError, TypeError, yaml.YAMLError) as error:
        print(json.dumps({"error": str(error)}, ensure_ascii=False))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
