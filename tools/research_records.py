from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path


EVIDENCE_STATUSES = {
    "proved/owner-checked",
    "proved/literature",
    "proved/agent",
    "verified-formally",
    "verified-computationally",
    "unverified",
    "open",
    "refuted",
    "disputed",
    "parked",
}

WORK_STATES = {
    "none",
    "draft-proof",
    "gap-identified",
    "proof-repair-in-progress",
    "verified-small-cases",
    "statement-needs-revision",
    "formalization-in-progress",
    "formal-statement-needs-review",
    "counterexample-candidate",
    "likely-false",
}

THREAD_STATUSES = {"active", "dormant", "parked", "closed"}
RESEARCH_MODES = {
    "bounded task",
    "directed investigation",
    "full-resolution campaign",
    "theory-development program",
    "none",
}


@dataclass(frozen=True)
class Claim:
    thread: str
    claim_id: str
    title: str
    status: str | None
    work_state: str | None
    statement: str | None
    dependencies_raw: str | None
    evidence_links: tuple[str, ...]
    path: Path
    block: str

    @property
    def key(self) -> str:
        return f"{self.thread}:{self.claim_id}"

    @property
    def dependency_keys(self) -> tuple[str, ...]:
        if not self.dependencies_raw or self.dependencies_raw.strip() == "none":
            return ()
        return tuple(
            f"{thread}:{claim_id}"
            for thread, claim_id in re.findall(
                r"([A-Za-z0-9._-]+):([A-Za-z0-9._-]+)",
                self.dependencies_raw,
            )
        )


@dataclass(frozen=True)
class ThreadRecord:
    slug: str
    path: Path
    title: str
    status: str | None
    mode: str | None
    claim_catalog: str | None


@dataclass(frozen=True)
class PaperClaim:
    theorem_label: str
    canonical_claim: str | None
    evidence_status: str | None
    last_checked: str | None
    path: Path
    proof_review: str | None = None
    writing_review: str | None = None


def field_value(text: str, name: str) -> str | None:
    match = re.search(rf"(?m)^{re.escape(name)}:[ \t]*(.*)$", text)
    if not match:
        return None
    value_lines = [match.group(1).strip()]
    position = match.end()
    for line in text[position:].splitlines()[1:]:
        if not line.strip():
            break
        if re.match(r"^[A-Za-z][A-Za-z ]+:\s*", line):
            break
        if line.startswith(("- ", "#", "|")):
            break
        value_lines.append(line.strip())
    return " ".join(part for part in value_lines if part).strip()


def section_text(text: str, name: str) -> str:
    match = re.search(
        rf"(?ms)^{re.escape(name)}:\s*\n(.*?)(?=\n[A-Za-z][A-Za-z ]+:|\n### |\Z)",
        text,
    )
    return match.group(1).strip() if match else ""


def without_fenced_code(text: str) -> str:
    """Mask fenced examples while retaining offsets into the original Markdown."""
    output = []
    fence = None
    for line in text.splitlines(keepends=True):
        if fence is None:
            match = re.match(r"^ {0,3}(`{3,}|~{3,})(.*)$", line.rstrip("\r\n"))
            if match and not (match[1][0] == "`" and "`" in match[2]):
                fence = match[1]
                output.append(re.sub(r"[^\r\n]", " ", line))
            else:
                output.append(line)
        else:
            if re.fullmatch(r" {0,3}" + re.escape(fence[0]) + "{" + str(len(fence)) + r",}\s*", line):
                fence = None
            output.append(re.sub(r"[^\r\n]", " ", line))
    return "".join(output)


def split_level_three_blocks(text: str, *, paper_labels: bool = False) -> list[tuple[str, str, str]]:
    identifier = r"[^\s{}—]+" if paper_labels else r"[A-Za-z0-9][A-Za-z0-9._:-]*"
    headings = list(
        re.finditer(
            rf"(?m)^###[ \t]+({identifier})(?:[ \t—]+[-— \t]*(.*))?$",
            without_fenced_code(text),
        )
    )
    blocks: list[tuple[str, str, str]] = []
    for index, heading in enumerate(headings):
        end = headings[index + 1].start() if index + 1 < len(headings) else len(text)
        blocks.append(
            (
                heading.group(1).strip(),
                (heading.group(2) or "").strip(),
                text[heading.start():end].strip(),
            )
        )
    return blocks


def statement_text(block: str, visible: str) -> str | None:
    start = re.search(r"(?m)^Statement:[ \t]*", visible)
    if start is None:
        return None
    end = re.compile(
        r"(?m)^(?:Status|Work state|Evidence|Dependencies|Owner check|"
        r"Known obstruction|Next decisive check):"
    ).search(visible, start.end())
    return block[start.end():end.start() if end else len(block)].strip()


def parse_claims(path: Path, thread: str) -> list[Claim]:
    if not path.exists():
        return []
    claims: list[Claim] = []
    for claim_id, title, block in split_level_three_blocks(
        path.read_text(encoding="utf-8")
    ):
        visible = without_fenced_code(block)
        if re.fullmatch(r"\d+\.", claim_id):
            claim_id = claim_id[:-1]
        evidence = section_text(visible, "Evidence")
        evidence_links = tuple(
            target
            for target in re.findall(r"\[[^\]]*\]\(([^)]+)\)", evidence)
            if not target.startswith(("http://", "https://"))
        )
        claims.append(
            Claim(
                thread=thread,
                claim_id=claim_id,
                title=title,
                status=field_value(visible, "Status"),
                work_state=field_value(visible, "Work state"),
                statement=statement_text(block, visible),
                dependencies_raw=field_value(visible, "Dependencies"),
                evidence_links=evidence_links,
                path=path,
                block=visible,
            )
        )
    return claims


def discover_threads(root: Path) -> list[ThreadRecord]:
    threads_root = root / "threads"
    records: list[ThreadRecord] = []
    if not threads_root.exists():
        return records
    for ledger in sorted(threads_root.glob("*/LEDGER.md")):
        text = ledger.read_text(encoding="utf-8")
        heading = re.search(r"(?m)^# Thread:\s*(.+)$", text)
        records.append(
            ThreadRecord(
                slug=ledger.parent.name,
                path=ledger.parent,
                title=heading.group(1).strip() if heading else ledger.parent.name,
                status=field_value(text, "Status"),
                mode=field_value(text, "Active mode"),
                claim_catalog=field_value(text, "Claim catalog"),
            )
        )
    return records


def parse_index(root: Path) -> dict[str, str]:
    path = root / "threads" / "INDEX.md"
    if not path.exists():
        return {}
    entries: dict[str, str] = {}
    pattern = re.compile(
        r"(?m)^\|\s*\[`?([^]`]+)`?\]\(([^)]+/LEDGER\.md)\)\s*\|\s*([^|]+?)\s*\|"
    )
    for match in pattern.finditer(path.read_text(encoding="utf-8")):
        target = (path.parent / match.group(2)).resolve()
        entries[target.parent.name] = match.group(3).strip()
    return entries


def parse_paper_claims(path: Path) -> list[PaperClaim]:
    if not path.exists():
        return []
    mappings: list[PaperClaim] = []
    for label, _title, block in split_level_three_blocks(
        path.read_text(encoding="utf-8"), paper_labels=True
    ):
        block = without_fenced_code(block)
        mappings.append(
            PaperClaim(
                theorem_label=label,
                canonical_claim=field_value(block, "Canonical claim"),
                evidence_status=field_value(block, "Evidence status"),
                last_checked=field_value(block, "Last checked"),
                path=path,
                proof_review=field_value(block, "Proof review"),
                writing_review=field_value(block, "Writing review"),
            )
        )
    return mappings
