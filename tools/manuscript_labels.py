"""Check a paper's claim map against literal labels in the active TeX inputs."""
from __future__ import annotations

import re
from pathlib import Path


RESULTS = {"theorem", "thm", "lemma", "lem", "proposition", "prop", "corollary",
           "cor", "fact", "claim"}
OTHER_STATEMENTS = {"definition", "example", "question", "problem", "remark",
                    "assumption", "hypothesis", "notation", "exercise", "conjecture", "conj"}
DISPLAYED_STATEMENTS = {"equation", "align", "alignat", "gather", "multline"}
CONDITIONALS = {"if", "ifx", "ifnum", "ifdim", "ifdefined", "ifcase", "ifcat", "ifodd",
                "ifcsname", "ifhmode", "ifvmode", "ifmmode", "ifinner", "iftrue", "iffalse"}
LITERALS = re.compile(
    r"\\begin\s*\{(verbatim\*?|lstlisting|minted|comment)\}.*?\\end\s*\{\1\}"
    r"|\\verb\*?([^\w\s]).*?\2|\\[%\\]|%[^\n]*", re.DOTALL
)
COMMAND = re.compile(
    r"\\(?P<declaration>newtheorem)\*?\s*\{(?P<env>[^{}]+)\}\s*"
    r"(?:\[[^\]]*\]\s*)?\{(?P<title>[^{}]+)\}"
    r"|\\(?P<command>includeonly|input|include|subfile|usepackage|RequirePackage|"
    r"documentclass|begin|end|label)\b\s*(?:\[[^\]]*\]\s*)?"
    r"(?:\{(?P<argument>[^{}]*)\}|(?P<bare>[^\s{}\\%]+))"
    r"|\\(?P<stop>endinput)\b"
)


def tex_text(path: Path) -> str:
    text = path.read_text(encoding="utf-8")

    def mask(segment: str) -> str:
        return re.sub(r"[^\n]", " ", segment)

    text = LITERALS.sub(lambda match: mask(match[0]), text)
    # Retain both alternatives for unknown conditions and only the live one for literal conditions.
    conditions = CONDITIONALS | set(re.findall(r"\\newif\s*\\(if[a-zA-Z@]+)", text))
    controls = re.compile(r"\\newif\s*\\if[a-zA-Z@]+|\\("
                          + "|".join(sorted(conditions | {"else", "fi"})) + r")(?![a-zA-Z@])")
    parts = []
    stack = []
    start = 0
    for token in controls.finditer(text):
        segment = text[start:token.start()]
        parts.append(mask(segment) if False in stack else segment)
        parts.append(mask(token[0]))
        name = token[1]
        if name in conditions:
            stack.append({"iffalse": False, "iftrue": True}.get(name))
        elif name == "else" and stack and stack[-1] is not None:
            stack[-1] = not stack[-1]
        elif name == "fi" and stack:
            stack.pop()
        start = token.end()
    parts.append(mask(text[start:]) if False in stack else text[start:])
    return "".join(parts)


def claim_label_problems(root: Path, paper: Path, mapped: set[str]) -> list[tuple[Path, str]]:
    main = paper / "main.tex"
    if not main.is_file():
        return [(main, "missing manuscript entry point")]
    problems: list[tuple[Path, str]] = []
    result_names = set(RESULTS)
    statement_names = RESULTS | OTHER_STATEMENTS | DISPLAYED_STATEMENTS
    labels: set[str] = set()
    results: list[tuple[Path, str, list[str]]] = []
    stack: list[tuple[str, list[str] | None]] = []
    active: set[Path] = set()
    packages: set[Path] = set()
    include_only: set[str] | None = None
    suffixes = {"usepackage": ".sty", "RequirePackage": ".sty", "documentclass": ".cls"}

    def scan(source: Path) -> None:
        nonlocal include_only
        active.add(source)
        text = tex_text(source)
        for token in COMMAND.finditer(text):
            if token["stop"]:
                break
            if token["declaration"]:
                env, title = token["env"], token["title"].strip().lower()
                statement_names.add(env)
                if title not in OTHER_STATEMENTS and title not in {"定義", "例", "注意", "問題", "記法", "仮定", "予想"}:
                    result_names.add(env)
                continue
            command = token["command"]
            value = (token["argument"] or token["bare"] or "").strip()
            if command == "includeonly":
                include_only = {item.strip().removesuffix(".tex") for item in value.split(",")}
            elif command == "begin":
                local = None
                if value.removesuffix("*") in result_names:
                    local = []
                    line = text.count("\n", 0, token.start()) + 1
                    results.append((source, f"{value} at line {line}", local))
                stack.append((value, local))
            elif command == "end":
                if stack and stack[-1][0] == value:
                    stack.pop()
                if value == "document":
                    break
            elif command == "label":
                if "\\" in value or "#" in value:
                    continue
                if stack and stack[-1][0].removesuffix("*") in statement_names:
                    if value in labels:
                        problems.append((source, f"duplicate statement label {value!r}"))
                    labels.add(value)
                    attached = stack[-1][1]
                    if attached is not None:
                        attached.append(value)
            else:
                is_package = command in suffixes
                for name in (value.split(",") if is_package else [value]):
                    name = name.strip()
                    if command == "include" and include_only is not None and name.removesuffix(".tex") not in include_only:
                        continue
                    filename = Path(name)
                    if not filename.suffix:
                        filename = Path(name + suffixes.get(command, ".tex"))
                    target = None
                    for base in (paper, source.parent):
                        candidate = base / filename
                        if candidate.is_file():
                            target = candidate.resolve()
                            break
                    if target is None or not target.is_relative_to(root) or target in active:
                        if not is_package:
                            problems.append((source, f"could not inspect {command} input {name!r}"))
                        continue
                    if is_package:
                        if target in packages:
                            continue
                        packages.add(target)
                    scan(target)
        active.remove(source)

    scan(main)
    for source, environment, attached in results:
        if not mapped.intersection(attached):
            detail = ", ".join(attached) if attached else "no literal label"
            problems.append((source, f"{environment} has no claim mapping ({detail})"))
    for label in sorted(mapped - labels):
        problems.append((paper / "CLAIMS.md", f"mapped label {label!r} is absent from the active manuscript statements"))
    return problems
