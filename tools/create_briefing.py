from __future__ import annotations

import argparse
import re
import sys
from datetime import datetime
from pathlib import Path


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


def build_briefing(root: Path, thread: str, question: str, recipient: str) -> str:
    root = root.resolve()
    question = " ".join(question.split())
    recipient = " ".join(recipient.split())
    thread_dir = root / "threads" / thread
    required = {
        "project foundations": root / "docs" / "PROJECT-FOUNDATIONS.md",
        "steering": root / "STEERING.md",
        "ledger": thread_dir / "LEDGER.md",
    }
    missing = [str(path) for path in required.values() if not path.exists()]
    if missing:
        raise FileNotFoundError("missing briefing source: " + ", ".join(missing))
    claims_path = thread_dir / "CLAIMS.md"
    claims = claims_path.read_text(encoding="utf-8") if claims_path.exists() else "No separate claim catalog."
    moment = now()
    return f"""# Research briefing: {question}

Date: {moment.isoformat(timespec='seconds')}
Prepared for: {recipient}
Prepared from: docs/PROJECT-FOUNDATIONS.md, STEERING.md, threads/{thread}/LEDGER.md, threads/{thread}/CLAIMS.md
Supersedes: none

## Delegated question

{question}

Return an exact mathematical statement, argument or counterexample, assumptions,
and any unresolved step. Distinguish proof, computation, source evidence, and
heuristic evidence.

## Applicable project foundations

{strip_title(required['project foundations'].read_text(encoding='utf-8'))}

## Current owner direction

{strip_title(required['steering'].read_text(encoding='utf-8'))}

## Established thread state

{strip_title(required['ledger'].read_text(encoding='utf-8'))}

## Durable claims and evidence

{strip_title(claims)}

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
    args = parser.parse_args(argv)
    try:
        content = build_briefing(args.root, args.thread, args.question, args.recipient)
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
