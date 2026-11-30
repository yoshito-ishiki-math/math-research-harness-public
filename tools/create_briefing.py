from __future__ import annotations

import argparse
import re
import sys
from datetime import datetime
from pathlib import Path

try:
    from tools.research_records import field_value, without_fenced_code
except ModuleNotFoundError:
    from research_records import field_value, without_fenced_code


def now() -> datetime:
    return datetime.now().astimezone()


def strip_title(text: str) -> str:
    lines = text.strip().splitlines()
    if lines and lines[0].startswith("# "):
        lines = lines[1:]
    return "\n".join(lines).strip()


def safe_slug(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "briefing"


def build_briefing(root: Path, thread: str, question: str, recipient: str,
                   *, include_foundations: bool = False) -> str:
    root = root.resolve()
    question = " ".join(question.split())
    recipient = " ".join(recipient.split())
    thread_dir = root / "threads" / thread
    ledger = thread_dir / "LEDGER.md"
    ledger_text = without_fenced_code(ledger.read_text(encoding="utf-8"))
    sources = []
    if include_foundations or "PROJECT-FOUNDATIONS.md" in ledger_text:
        sources.append(("Applicable project foundations", root / "docs/PROJECT-FOUNDATIONS.md"))
    sources.extend([("Current owner direction", root / "STEERING.md"),
                    ("Established thread state", ledger)])
    catalog = field_value(ledger_text, "Claim catalog")
    if catalog and catalog != "inline":
        sources.append(("Durable claims and evidence", thread_dir / catalog))
    elif not catalog and (thread_dir / "CLAIMS.md").is_file():
        sources.append(("Durable claims and evidence", thread_dir / "CLAIMS.md"))
    provenance = ", ".join(path.relative_to(root).as_posix() for _, path in sources)
    sections = "\n\n".join(
        f"## {heading}\n\n{strip_title(path.read_text(encoding='utf-8'))}"
        for heading, path in sources
    )
    moment = now()
    return f"""# Research briefing: {question}

Date: {moment.isoformat(timespec='seconds')}
Prepared for: {recipient}
Prepared from: {provenance}
Supersedes: none

## Delegated question

{question}

Return an exact mathematical statement, argument or counterexample, assumptions,
and any unresolved step. Distinguish proof, computation, source evidence, and
heuristic evidence.

{sections}

## Authority boundary

Investigate only the delegated question using the stated scope and conventions.
Do not change owner direction, claim status, paper content, or repository state.
Return proposed conclusions with their provenance for audit by the lead agent.
"""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Create a repository-independent research briefing.")
    parser.add_argument("thread")
    parser.add_argument("--question", required=True)
    parser.add_argument("--recipient", default="external collaborator")
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--output", type=Path)
    parser.add_argument("--stdout", action="store_true")
    parser.add_argument("--include-foundations", action="store_true",
                        help="include shared foundations even when the ledger does not cite them")
    args = parser.parse_args(argv)
    try:
        content = build_briefing(args.root, args.thread, args.question, args.recipient,
                                 include_foundations=args.include_foundations)
    except FileNotFoundError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    if args.stdout:
        print(content, end="")
        return 0
    moment = now()
    output = args.output or (
        args.root
        / "briefings"
        / "outbound"
        / f"{moment.strftime('%Y-%m-%d-%H%M%S')}-{args.thread}-{safe_slug(args.question)[:48]}.md"
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        print(f"Error: output already exists: {output}", file=sys.stderr)
        return 1
    output.write_text(content, encoding="utf-8")
    print(f"Created briefing: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
