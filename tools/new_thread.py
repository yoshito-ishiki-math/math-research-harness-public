from __future__ import annotations

import argparse
import re
import sys
from datetime import datetime
from pathlib import Path

try:
    from tools.research_records import RESEARCH_MODES, THREAD_STATUSES
except ModuleNotFoundError:  # Direct execution starts with tools/ on sys.path.
    from research_records import RESEARCH_MODES, THREAD_STATUSES


SLUG_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def timestamp() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def insert_index_row(index_text: str, row: str) -> str:
    lines = index_text.rstrip().splitlines()
    table_rows = [index for index, line in enumerate(lines) if line.startswith("|")]
    if len(table_rows) < 2:
        raise ValueError("threads/INDEX.md does not contain the expected table")
    lines.insert(table_rows[-1] + 1, row)
    return "\n".join(lines) + "\n"


def single_line(value: str) -> str:
    return " ".join(value.split()).replace("|", "\\|")


def create_thread(
    root: Path,
    slug: str,
    title: str,
    focus: str,
    status: str,
    mode: str,
    agent: str,
    dry_run: bool = False,
) -> list[Path]:
    root = root.resolve()
    if not SLUG_PATTERN.fullmatch(slug):
        raise ValueError("thread slug must use lowercase kebab-case")
    if status not in THREAD_STATUSES:
        raise ValueError(f"invalid thread status: {status}")
    if mode not in RESEARCH_MODES:
        raise ValueError(f"invalid research mode: {mode}")

    thread_dir = root / "threads" / slug
    if thread_dir.exists():
        raise FileExistsError(f"thread already exists: {thread_dir}")
    index_path = root / "threads" / "INDEX.md"
    if not index_path.exists():
        raise FileNotFoundError(f"thread index not found: {index_path}")

    now = timestamp()
    title = single_line(title)
    focus = single_line(focus)
    ledger = f"""# Thread: {title}

Status: {status}
Active mode: {mode}
Last updated: {now} by {agent}
Claim catalog: CLAIMS.md
Active state: none

## Owner direction

Record the owner-authorized target, priorities, and exclusions here.

## Conventions

Record only conventions needed to interpret current state.

## Current theory map

No mathematical results have been established in this thread.

## Durable claims

Exact claims and provenance belong in [`CLAIMS.md`](CLAIMS.md).

## Current opportunities

- Identify the first decisive question within the authorized scope.
"""
    claims = f"""# Durable claims: {title}

No durable claims have been admitted.
"""
    index_text = insert_index_row(
        index_path.read_text(encoding="utf-8"),
        f"| [`{slug}`]({slug}/LEDGER.md) | {status} | {focus} |",
    )
    created = [thread_dir / "LEDGER.md", thread_dir / "CLAIMS.md", thread_dir / "notes" / ".gitkeep"]
    if dry_run:
        return created

    (thread_dir / "notes").mkdir(parents=True)
    created[0].write_text(ledger, encoding="utf-8")
    created[1].write_text(claims, encoding="utf-8")
    created[2].write_text("", encoding="utf-8")
    index_path.write_text(index_text, encoding="utf-8")
    return created


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Create a new authorized research thread.")
    parser.add_argument("slug")
    parser.add_argument("--title")
    parser.add_argument("--focus", required=True)
    parser.add_argument("--status", choices=sorted(THREAD_STATUSES), default="active")
    parser.add_argument("--mode", choices=sorted(RESEARCH_MODES), default="none")
    parser.add_argument("--agent", default="codex")
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    try:
        paths = create_thread(
            args.root,
            args.slug,
            args.title or args.slug.replace("-", " "),
            args.focus,
            args.status,
            args.mode,
            args.agent,
            args.dry_run,
        )
    except (ValueError, FileExistsError, FileNotFoundError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    action = "Would create" if args.dry_run else "Created"
    print(f"{action} thread {args.slug}:")
    for path in paths:
        print(f"  {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
