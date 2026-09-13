from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

try:
    from tools.research_records import discover_threads, parse_claims
except ModuleNotFoundError:  # Direct execution starts with tools/ on sys.path.
    from research_records import discover_threads, parse_claims


def collect_status(root: Path) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for thread in discover_threads(root.resolve()):
        catalog = thread.path / thread.claim_catalog if thread.claim_catalog and thread.claim_catalog != "inline" else None
        claims = parse_claims(catalog, thread.slug) if catalog else []
        counts = Counter(claim.status or "missing" for claim in claims)
        rows.append(
            {
                "thread": thread.slug,
                "title": thread.title,
                "status": thread.status,
                "mode": thread.mode,
                "claims": len(claims),
                "claim_statuses": dict(sorted(counts.items())),
            }
        )
    return rows


def render_table(rows: list[dict[str, object]]) -> str:
    if not rows:
        return "No research threads found."
    rendered = ["Thread | Status | Mode | Claims", "--- | --- | --- | ---"]
    for row in rows:
        statuses = row["claim_statuses"]
        detail = ", ".join(f"{key}={value}" for key, value in statuses.items()) if statuses else "none"
        rendered.append(
            f"{row['thread']} | {row['status']} | {row['mode']} | {row['claims']} ({detail})"
        )
    return "\n".join(rendered)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Summarize all durable research threads.")
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args(argv)
    rows = collect_status(args.root)
    if args.as_json:
        print(json.dumps({"threads": rows}, indent=2))
    else:
        print(render_table(rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
