"""Find passages for the writer to inspect in masked TeX sources."""
from __future__ import annotations

import re
from bisect import bisect_right

# Every match is a question. For example an overline may denote conjugation.
COMMON = {
    "closure": r"\\overline(?![A-Za-z])",
    "naturals": r"\\(?:mathbb\s*(?:\{\s*N\s*\}|N(?![a-zA-Z]))|N(?![A-Za-z]))",
    "one-based": (r"(?:_\s*\{?\s*[a-zA-Z]\s*(?:=|\\ge(?:q(?:slant)?)?(?![A-Za-z])|≥)\s*1(?!\d)"
                  r"|(?<![a-zA-Z])[nijkm]\s*(?:\\ge(?:q(?:slant)?)?(?![A-Za-z])|≥)\s*1(?!\d)"
                  r"|(?<![a-zA-Z])[nijkm]\s*=\s*1\s*[,，]\s*2\s*[,，]"
                  r"|(?<![a-zA-Z])([a-zA-Z])_\{?1\}?\s*[,，]\s*\1_\{?2\}?\s*[,，]\s*(?:\\(?:l?dots|cdots)|…)"
                  r"|\\(?:Z|mathbb\s*\{\s*Z\s*\})\s*_\s*\{?\s*(?:\\ge(?:q(?:slant)?)?\s*1|>\s*0)(?!\d))"),
    "scale": (r"(?<![\d.])1\s*/\s*n(?![a-zA-Z])"
              r"|\\[dt]?frac\s*(?:\{\s*1\s*\}|1)\s*(?:\{\s*n\s*\}|n(?![a-zA-Z]))"),
}
ENGLISH = {"give": r"(?i:\bgive\b)", "suppose": r"(?i:\bsuppose\b)"}
TOKENS = re.compile(r"\\(?:(begin|end)\s*\{([^{}]+)\}|((?:sub)*section|emph)(?![A-Za-z]))")
DECLARATION = re.compile(r"\\newtheorem\*?\s*\{([^{}]+)\}\s*(?:\[[^]]*\]\s*)?\{([^{}]+)\}")


MATH_SHIFT = re.compile(r"\\[\\$()\[\]]|\$\$?")
CLOSE = {"$": "$", "$$": "$$", r"\(": r"\)", r"\[": r"\]"}
JOIN = re.compile(r"[ \t]*[-‐‑]([^\W\d_]+|\\[A-Za-z]+)")


def metric_compounds(text, start):
    """Pair the delimiters first. The minus in '$x$ and $-y$' starts a new formula."""
    opened = None
    for mark in MATH_SHIFT.finditer(text, start):
        token = mark[0]
        if opened is None:
            if token in CLOSE:
                opened = mark
            continue
        if token != CLOSE[opened[0]]:
            continue
        first, opened = opened, None
        if token not in {"$", r"\)"}:
            continue
        join = JOIN.match(text, mark.end())
        if not join:
            continue
        symbol = text[first.end():mark.start()].strip()
        if not symbol or re.fullmatch(r"\d+(?:[./]\d+)?", symbol):
            continue
        # Radius/tolerance examples. Keep ambiguous symbols
        # and author-defined macros visible for contextual review.
        if (symbol in {r"\epsilon", r"\varepsilon", "ε"}
                and join[1].startswith(("net", "separated", "ネット", "分離"))):
            continue
        yield first.start(), join.end()


def scan(discovery: dict, language: str, focus: dict, example_vocabulary: bool = False) -> dict[str, str]:
    """Traverse literal includes in order, retaining proof and definition context."""
    texts = discovery["texts"]
    definitions = {"definition", "def", "defn", "defi", "dfn", "定義"}
    patterns = {**COMMON, **(ENGLISH if language == "en" and example_vocabulary else {})}
    positions = {}
    for source, text in texts.items():
        positions[source] = [0] + [m.end() for m in re.finditer("\n", text)]
        for name, title in DECLARATION.findall(text):
            if re.search("definition|定義", title, re.I):
                definitions.add(name)
    hits = {}
    stack = []
    active = set()
    in_body = not re.search(r"\\begin\s*\{document\}", texts[discovery["main"]])

    def location(source, offset):
        starts = positions[source]
        line = bisect_right(starts, offset)
        return f"{source}:{line}:{offset - starts[line - 1] + 1}"

    def touches(source, start, end):
        if not focus:
            return True
        starts = positions[source]
        lo = bisect_right(starts, start)
        hi = bisect_right(starts, max(start, end - 1))
        return any(a <= hi and b >= lo for a, b in focus.get(source, []))

    def visit(source):
        nonlocal in_body
        if source in active:
            raise ValueError(f"cyclic manuscript input: {source}")
        active.add(source)
        text = texts[source]
        events = [(m.start(), m.end(), m[1] or m[3], m[2]) for m in TOKENS.finditer(text)]
        events.extend((offset, offset, "input", target)
                      for offset, target, package in discovery["includes"][source]
                      if not package and target in texts)
        body_start = 0 if in_body else None
        previous = 0
        # Track intersections even when a definition starts outside a focused range.
        for start, end, kind, value in sorted(events, key=lambda e: e[0]) + [(len(text), len(text), "eof", "")]:
            if stack and touches(source, previous, end):
                for frame in stack:
                    frame["touched"] = True
            previous = end
            if kind == "input":
                visit(value)
                if in_body and body_start is None:
                    body_start = end
            elif kind == "begin" and value == "document":
                in_body = True
                body_start = end
            elif not in_body:
                continue
            elif kind == "begin" and value.rstrip("*") in definitions | {"proof", "証明"}:
                stack.append({"env": value, "at": location(source, start),
                              "touched": touches(source, start, end), "emph": False})
            elif kind == "end" and stack and stack[-1]["env"] == value:
                frame = stack.pop()
                if value.rstrip("*") in definitions and frame["touched"] and not frame["emph"]:
                    hits["definition-emphasis@" + frame["at"]] = value
            elif kind == "emph":
                for frame in stack:
                    frame["emph"] = True
            elif kind.endswith("section") and touches(source, start, end):
                if any(frame["env"].rstrip("*") in {"proof", "証明"} for frame in stack):
                    hits["proof-heading@" + location(source, start)] = kind
        if body_start is not None and (not focus or source in focus):
            for a, b in metric_compounds(text, body_start):
                if touches(source, a, b):
                    hits["metric-hyphen@" + location(source, a)] = " ".join(text[a:b].split())
            for code, pattern in patterns.items():
                for m in re.compile(pattern).finditer(text, body_start):
                    if touches(source, m.start(), m.end()):
                        hits[code + "@" + location(source, m.start())] = " ".join(m[0].split())
        active.remove(source)

    visit(discovery["main"])
    for frame in stack:
        if frame["touched"]:
            hits["open-environment@" + frame["at"]] = frame["env"]
    return dict(sorted(hits.items()))
