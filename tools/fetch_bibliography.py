from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable
from urllib.parse import urlencode

try:
    from tools.reference_catalog import audit, refresh_catalog
    from tools.reference_utils import sha256, slugify, write_bytes_atomic, write_json_atomic
except ModuleNotFoundError:  # Direct execution starts with tools/ on sys.path.
    from reference_catalog import audit, refresh_catalog
    from reference_utils import sha256, slugify, write_bytes_atomic, write_json_atomic


ZBMATH_API = "https://api.zbmath.org/v1"
ZBMATH_MATCHER = "https://zbmath.org/citationmatching/match"
MATHSCINET_GETITEM = "https://www.ams.org/mathscinet-getitem"
ZBMATH_TERMS = "https://api.zbmath.org/v1/static/terms-and-conditions.html"


@dataclass(frozen=True)
class HttpResponse:
    body: bytes
    request_url: str
    effective_url: str
    status: int
    headers: dict[str, str]


Downloader = Callable[[str, str, str | None], HttpResponse]


def now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def user_agent() -> str:
    return os.environ.get(
        "RESEARCH_HARNESS_USER_AGENT",
        "math-research-harness/0.1 (bibliographic metadata fetcher)",
    )


def _curl_headers(path: Path) -> dict[str, str]:
    blocks = re.split(r"\r?\n\r?\n", path.read_text(encoding="iso-8859-1"))
    final = next((block for block in reversed(blocks) if block.startswith("HTTP/")), "")
    headers: dict[str, str] = {}
    for line in final.splitlines()[1:]:
        if ":" in line:
            name, value = line.split(":", 1)
            headers[name.strip().casefold()] = value.strip()
    return headers


def curl_get(url: str, accept: str, cookie: str | None = None) -> HttpResponse:
    curl = shutil.which("curl")
    if curl is None:
        raise RuntimeError("curl is required for bibliographic API requests")
    request_headers = [f"Accept: {accept}", f"User-Agent: {user_agent()}"]
    if cookie:
        request_headers.append(f"Cookie: {cookie}")
    with tempfile.TemporaryDirectory(prefix="fetch-bibliography-") as temporary_raw:
        temporary = Path(temporary_raw)
        body_path = temporary / "response.body"
        headers_path = temporary / "response.headers"
        completed = subprocess.run(
            [
                curl,
                "-L",
                "--fail-with-body",
                "--silent",
                "--show-error",
                "--connect-timeout",
                "15",
                "--max-time",
                "45",
                "-H",
                "@-",
                "-D",
                str(headers_path),
                "-o",
                str(body_path),
                "-w",
                "%{http_code}\n%{url_effective}",
                url,
            ],
            input=("\n".join(request_headers) + "\n").encode("utf-8"),
            capture_output=True,
        )
        status_text, _, effective_url = completed.stdout.decode(
            "utf-8", errors="replace"
        ).partition("\n")
        status = int(status_text) if status_text.isdigit() else 0
        if completed.returncode != 0:
            if "mathscinet" in url.casefold() and status in {401, 403}:
                raise RuntimeError(
                    "MathSciNet denied access; an active subscription or remote-access "
                    "session is required"
                )
            message = completed.stderr.decode("utf-8", errors="replace").strip()
            raise RuntimeError(f"curl failed while requesting {url}: {message}")
        return HttpResponse(
            body=body_path.read_bytes(),
            request_url=url,
            effective_url=effective_url.strip() or url,
            status=status,
            headers=_curl_headers(headers_path),
        )


def normalize_doi(value: str) -> str:
    cleaned = value.strip()
    cleaned = re.sub(r"^https?://(?:dx\.)?doi\.org/", "", cleaned, flags=re.I)
    cleaned = re.sub(r"^doi:\s*", "", cleaned, flags=re.I)
    if not cleaned.startswith("10.") or "/" not in cleaned:
        raise ValueError(f"not a DOI: {value!r}")
    return cleaned.rstrip(". ").casefold()


def normalize_arxiv(value: str) -> str:
    cleaned = value.strip()
    cleaned = re.sub(r"^arxiv:\s*", "", cleaned, flags=re.I)
    cleaned = re.sub(r"^https?://arxiv\.org/(?:abs|pdf)/", "", cleaned, flags=re.I)
    cleaned = re.sub(r"\.pdf$", "", cleaned, flags=re.I)
    if not re.fullmatch(r"(?:\d{4}\.\d{4,5}|[a-z-]+(?:\.[A-Z]{2})?/\d{7})(?:v\d+)?", cleaned, re.I):
        raise ValueError(f"not an arXiv identifier: {value!r}")
    return cleaned


def base_arxiv(value: str) -> str:
    return re.sub(r"v\d+$", "", normalize_arxiv(value), flags=re.I)


def normalize_mr(value: str) -> str:
    match = re.fullmatch(r"\s*(?:MR)?\s*(\d{1,7})(?:\s*\([^)]*\))?\s*", value, re.I)
    if not match:
        raise ValueError(f"not an MR number: {value!r}")
    return f"MR{int(match.group(1)):07d}"


def normalize_zbmath_id(value: str) -> str:
    cleaned = re.sub(r"^(?:zbmath|zbl)\s*:?\s*", "", value.strip(), flags=re.I)
    if not re.fullmatch(r"[A-Za-z]*\d+(?:\.\d+)?", cleaned):
        raise ValueError(f"not a zbMATH identifier: {value!r}")
    return cleaned


def decode_json(response: HttpResponse, provider: str) -> dict[str, object]:
    try:
        payload = json.loads(response.body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise RuntimeError(f"{provider} did not return valid JSON") from error
    if not isinstance(payload, dict):
        raise RuntimeError(f"{provider} returned a non-object JSON response")
    return payload


def zbmath_search(
    kind: str, value: str, downloader: Downloader = curl_get
) -> tuple[list[dict[str, object]], HttpResponse]:
    if kind not in {"doi", "arxiv"}:
        raise ValueError(f"unsupported zbMATH search kind: {kind}")
    query_value = normalize_doi(value) if kind == "doi" else base_arxiv(value)
    query = f'en:"{query_value}"'
    parameters = urlencode({"search_string": query, "results_per_page": 10})
    url = f"{ZBMATH_API}/document/_search?{parameters}"
    response = downloader(url, "application/json", None)
    payload = decode_json(response, "zbMATH")
    records = payload.get("result", [])
    if not isinstance(records, list):
        raise RuntimeError("zbMATH search response lacks a result list")
    return [record for record in records if isinstance(record, dict)], response


def zbmath_document(
    identifier: str, downloader: Downloader = curl_get
) -> tuple[dict[str, object], HttpResponse]:
    cleaned = normalize_zbmath_id(identifier)
    response = downloader(f"{ZBMATH_API}/document/{cleaned}", "application/json", None)
    payload = decode_json(response, "zbMATH")
    record = payload.get("result")
    if not isinstance(record, dict):
        raise RuntimeError("zbMATH document response lacks a result object")
    return record, response


def citation_candidates(
    citation: str,
    *,
    limit: int = 5,
    minimum_score: float = 5.0,
    downloader: Downloader = curl_get,
) -> tuple[list[dict[str, object]], HttpResponse]:
    if not citation.strip():
        raise ValueError("citation text is empty")
    parameters = {"q": citation, "n": limit, "m": minimum_score, "f": "utf8"}
    response = downloader(f"{ZBMATH_MATCHER}?{urlencode(parameters)}", "application/json", None)
    payload = decode_json(response, "zbMATH Citation Matcher")
    records = payload.get("results", [])
    if not isinstance(records, list):
        raise RuntimeError("zbMATH Citation Matcher response lacks a results list")
    return [record for record in records if isinstance(record, dict)], response


def record_links(record: dict[str, object], link_type: str) -> list[str]:
    values: list[str] = []
    links = record.get("links", [])
    if not isinstance(links, list):
        return values
    for link in links:
        if not isinstance(link, dict) or str(link.get("type", "")).casefold() != link_type:
            continue
        identifier = link.get("identifier")
        if isinstance(identifier, str) and identifier:
            values.append(identifier)
    return values


def exact_matches(
    records: list[dict[str, object]], kind: str, value: str
) -> list[dict[str, object]]:
    matches: list[dict[str, object]] = []
    for record in records:
        candidates = record_links(record, kind)
        if kind == "doi":
            wanted = normalize_doi(value)
            normalized = []
            for candidate in candidates:
                try:
                    normalized.append(normalize_doi(candidate))
                except ValueError:
                    pass
            if wanted in normalized:
                matches.append(record)
        elif kind == "arxiv":
            wanted = base_arxiv(value).casefold()
            normalized = []
            for candidate in candidates:
                try:
                    normalized.append(base_arxiv(candidate).casefold())
                except ValueError:
                    pass
            if wanted in normalized:
                matches.append(record)
    return matches


def _first_dict(value: object) -> dict[str, object]:
    if isinstance(value, list):
        for item in value:
            if isinstance(item, dict):
                return item
    return {}


def normalize_zbmath_record(record: dict[str, object]) -> dict[str, object]:
    contributors = record.get("contributors", {})
    authors_raw = contributors.get("authors", []) if isinstance(contributors, dict) else []
    authors = [
        str(author.get("name"))
        for author in authors_raw
        if isinstance(author, dict) and author.get("name")
    ]

    title_raw = record.get("title", {})
    title = str(title_raw.get("title", "")) if isinstance(title_raw, dict) else str(title_raw or "")
    subtitle = title_raw.get("subtitle") if isinstance(title_raw, dict) else None
    if subtitle:
        title = f"{title}: {subtitle}"

    source = record.get("source", {})
    source = source if isinstance(source, dict) else {}
    series = _first_dict(source.get("series"))
    book = _first_dict(source.get("book"))
    container = str(series.get("title") or book.get("title") or "")

    year_raw = record.get("year") or series.get("year") or book.get("year")
    try:
        year: int | None = int(str(year_raw)) if year_raw not in {None, ""} else None
    except ValueError:
        year = None

    doi = record_links(record, "doi")
    arxiv = record_links(record, "arxiv")
    mr = record_links(record, "mr") + record_links(record, "mathscinet")
    msc_raw = record.get("msc", [])
    msc = [
        str(entry.get("code"))
        for entry in msc_raw
        if isinstance(entry, dict) and entry.get("code")
    ] if isinstance(msc_raw, list) else []

    internal_id = str(record.get("id", ""))
    zbl_number = str(record.get("identifier", ""))
    persistent = doi[0] if doi else (f"arXiv:{arxiv[0]}" if arxiv else f"zbMATH:{internal_id}")
    return {
        "authors": authors,
        "title": title,
        "year": year,
        "publication": str(source.get("source", "")),
        "container_title": container,
        "volume": str(series.get("volume") or book.get("volume") or ""),
        "issue": str(series.get("issue") or book.get("issue") or ""),
        "pages": str(source.get("pages") or series.get("pages") or book.get("pages") or ""),
        "publisher": str(series.get("publisher") or book.get("publisher") or ""),
        "doi": doi[0] if doi else "",
        "arxiv_id": arxiv[0] if arxiv else "",
        "mr_number": mr[0] if mr else "",
        "zbmath_id": internal_id,
        "zbl_number": zbl_number,
        "msc": msc,
        "persistent_identifier": persistent,
    }


def parse_bibtex(text: str) -> tuple[str, str, dict[str, str]]:
    header = re.search(r"@([A-Za-z]+)\s*[{(]\s*([^,]+),", text)
    if not header:
        raise RuntimeError("MathSciNet response is not a BibTeX entry")
    entry_type, citation_key = header.group(1).casefold(), header.group(2).strip()
    position = header.end()
    fields: dict[str, str] = {}
    while position < len(text):
        match = re.search(r"([A-Za-z][A-Za-z0-9_-]*)\s*=\s*", text[position:])
        if not match:
            break
        name = match.group(1).casefold()
        value_start = position + match.end()
        if value_start >= len(text):
            break
        opener = text[value_start]
        if opener in "{\"":
            closer = "}" if opener == "{" else "\""
            depth = 0
            cursor = value_start + 1
            while cursor < len(text):
                character = text[cursor]
                if opener == "{" and character == "{" and text[cursor - 1] != "\\":
                    depth += 1
                elif character == closer and text[cursor - 1] != "\\":
                    if depth == 0:
                        break
                    depth -= 1
                cursor += 1
            if cursor >= len(text):
                raise RuntimeError(f"unterminated BibTeX field: {name}")
            value = text[value_start + 1 : cursor]
            position = cursor + 1
        else:
            cursor = text.find(",", value_start)
            if cursor < 0:
                cursor = len(text)
            value = text[value_start:cursor].strip()
            position = cursor + 1
        fields[name] = re.sub(r"\s+", " ", value).strip()
    return entry_type, citation_key, fields


def normalize_mathscinet_bibtex(text: str, mr_number: str) -> dict[str, object]:
    _entry_type, _citation_key, fields = parse_bibtex(text)
    year_raw = fields.get("year", "")
    year = int(year_raw) if year_raw.isdigit() else None
    doi = fields.get("doi", "")
    authors = [part.strip() for part in fields.get("author", "").split(" and ") if part.strip()]
    return {
        "authors": authors,
        "title": fields.get("title", ""),
        "year": year,
        "publication": fields.get("journal") or fields.get("booktitle", ""),
        "container_title": fields.get("journal") or fields.get("booktitle", ""),
        "volume": fields.get("volume", ""),
        "issue": fields.get("number", ""),
        "pages": fields.get("pages", ""),
        "publisher": fields.get("publisher", ""),
        "doi": doi,
        "arxiv_id": fields.get("eprint", ""),
        "mr_number": normalize_mr(mr_number),
        "zbmath_id": "",
        "zbl_number": fields.get("zblnumber", ""),
        "msc": [],
        "persistent_identifier": doi or normalize_mr(mr_number),
    }


def mathscinet_bibtex(
    mr_number: str,
    *,
    cookie: str | None = None,
    downloader: Downloader = curl_get,
) -> tuple[str, HttpResponse]:
    normalized = normalize_mr(mr_number)
    url = f"{MATHSCINET_GETITEM}?{urlencode({'mr': normalized[2:], 'return': 'bibtex'})}"
    response = downloader(url, "text/plain, application/x-bibtex, text/html", cookie)
    text = response.body.decode("utf-8", errors="replace")
    parse_bibtex(text)
    return text, response


def empty_value(value: object) -> bool:
    return value is None or value == "" or value == []


def merge_identity(
    payload: dict[str, object],
    incoming: dict[str, object],
    *,
    provider: str,
    record_id: str,
    retrieved_at: str,
) -> list[dict[str, object]]:
    identity = payload.setdefault("bibliographic_identity", {})
    if not isinstance(identity, dict):
        raise RuntimeError("bibliographic_identity is not an object")
    provenance = payload.setdefault("field_provenance", {})
    if not isinstance(provenance, dict):
        raise RuntimeError("field_provenance is not an object")
    conflicts = payload.setdefault("bibliographic_conflicts", [])
    if not isinstance(conflicts, list):
        raise RuntimeError("bibliographic_conflicts is not a list")

    new_conflicts: list[dict[str, object]] = []
    for field, value in incoming.items():
        if empty_value(value):
            continue
        existing = identity.get(field)
        if empty_value(existing):
            identity[field] = value
            provenance[field] = {
                "provider": provider,
                "record_id": record_id,
                "retrieved_at": retrieved_at,
            }
        elif existing != value:
            conflict = {
                "field": field,
                "existing": existing,
                "incoming": value,
                "provider": provider,
                "record_id": record_id,
                "detected_at": retrieved_at,
            }
            signature = (
                field,
                provider,
                record_id,
                json.dumps(value, sort_keys=True, ensure_ascii=False),
            )
            known = {
                (
                    item.get("field"),
                    item.get("provider"),
                    item.get("record_id"),
                    json.dumps(item.get("incoming"), sort_keys=True, ensure_ascii=False),
                )
                for item in conflicts
                if isinstance(item, dict)
            }
            if signature not in known:
                conflicts.append(conflict)
                new_conflicts.append(conflict)
    return new_conflicts


def default_item(root: Path, kind: str, value: str) -> tuple[Path, str, str, str]:
    if kind == "arxiv":
        key = normalize_arxiv(value)
        return root / "items" / "arxiv" / key, f"arxiv:{key}", "arxiv", key
    if kind == "doi":
        key = f"doi-{slugify(normalize_doi(value))}"
    elif kind == "mr":
        key = normalize_mr(value).casefold()
    else:
        key = f"zbmath-{slugify(value)}"
    return root / "items" / "papers" / key, f"paper:{key}", "paper", key


def resolve_item(
    root: Path, kind: str, value: str, item_argument: Path | None
) -> tuple[Path, dict[str, object]]:
    root = root.resolve()
    if item_argument is None:
        item, item_id, item_kind, key = default_item(root, kind, value)
    else:
        candidate = item_argument if item_argument.is_absolute() else root / item_argument
        item = candidate.parent if candidate.name == "item.json" else candidate
        item = item.resolve()
        if not item.is_relative_to(root):
            raise ValueError("--item must be inside the references workspace")
        item_id, item_kind, key = "", "", item.name

    metadata_path = item / "item.json"
    if metadata_path.is_file():
        payload = json.loads(metadata_path.read_text(encoding="utf-8"))
        if not isinstance(payload, dict):
            raise RuntimeError(f"item metadata is not an object: {metadata_path}")
    else:
        if item_argument is not None:
            raise RuntimeError("--item must name an existing item directory or item.json")
        payload = {
            "schema_version": 2,
            "id": item_id,
            "kind": item_kind,
            "key": key,
            "item_path": item.relative_to(root).as_posix(),
            "resources": {},
        }
    return item, payload


def source_entry(
    provider: str,
    record_id: str,
    retrieved_at: str,
    response: HttpResponse,
    path: Path,
    root: Path,
) -> dict[str, object]:
    license_name = (
        "CC-BY-SA-4.0"
        if provider == "zbmath"
        else "MathSciNet subscription and AMS terms apply"
    )
    entry: dict[str, object] = {
        "provider": provider,
        "record_id": record_id,
        "retrieved_at": retrieved_at,
        "request_url": response.request_url,
        "effective_url": response.effective_url,
        "http_status": response.status,
        "path": path.relative_to(root).as_posix(),
        "sha256": sha256(path),
        "license": license_name,
    }
    if provider == "zbmath":
        entry["attribution"] = "zbMATH Open, FIZ Karlsruhe"
        entry["terms_url"] = ZBMATH_TERMS
    return entry


def cached_result(
    payload: dict[str, object],
    *,
    root: Path,
    item: Path,
    provider: str,
    record_id: str | None = None,
) -> dict[str, object] | None:
    sources = payload.get("metadata_sources", [])
    if not isinstance(sources, list):
        return None
    for source in reversed(sources):
        if not isinstance(source, dict) or source.get("provider") != provider:
            continue
        if record_id is not None and source.get("record_id") != record_id:
            continue
        raw = source.get("path")
        expected_hash = source.get("sha256")
        if not isinstance(raw, str) or not isinstance(expected_hash, str):
            continue
        path = (root.resolve() / raw).resolve()
        if (
            not path.is_relative_to(root.resolve())
            or not path.is_file()
            or sha256(path) != expected_hash
        ):
            continue
        return {
            "status": "cached",
            "provider": provider,
            "record_id": source.get("record_id"),
            "item": item.relative_to(root.resolve()).as_posix(),
            "bibliographic_identity": payload.get("bibliographic_identity", {}),
            "metadata_path": raw,
            "audit": audit(root),
        }
    return None


def bibtex_escape(value: object) -> str:
    return re.sub(r"\s+", " ", str(value)).replace("{", r"\{").replace("}", r"\}").strip()


def make_bibtex(identity: dict[str, object], key: str) -> str:
    fields: list[tuple[str, object]] = []
    authors = identity.get("authors", [])
    if isinstance(authors, list) and authors:
        fields.append(("author", " and ".join(str(author) for author in authors)))
    mapping = [
        ("title", "title"),
        ("journal", "container_title"),
        ("year", "year"),
        ("volume", "volume"),
        ("number", "issue"),
        ("pages", "pages"),
        ("publisher", "publisher"),
        ("doi", "doi"),
        ("eprint", "arxiv_id"),
        ("mrnumber", "mr_number"),
        ("zblnumber", "zbl_number"),
    ]
    for bib_name, identity_name in mapping:
        value = identity.get(identity_name)
        if not empty_value(value):
            fields.append((bib_name, value))
    lines = [f"@article{{{slugify(key)},"]
    lines.extend(f"  {name} = {{{bibtex_escape(value)}}}," for name, value in fields)
    lines.append("}")
    return "\n".join(lines) + "\n"


def save_result(
    *,
    root: Path,
    item: Path,
    payload: dict[str, object],
    provider: str,
    record_id: str,
    response: HttpResponse,
    raw_name: str,
    identity: dict[str, object],
) -> dict[str, object]:
    root = root.resolve()
    retrieved_at = now()
    raw_path = item / "metadata" / raw_name
    write_bytes_atomic(raw_path, response.body)
    source = source_entry(provider, record_id, retrieved_at, response, raw_path, root)
    sources = payload.setdefault("metadata_sources", [])
    if not isinstance(sources, list):
        raise RuntimeError("metadata_sources is not a list")
    sources[:] = [
        entry
        for entry in sources
        if not (
            isinstance(entry, dict)
            and entry.get("provider") == provider
            and entry.get("record_id") == record_id
        )
    ]
    sources.append(source)
    conflicts = merge_identity(
        payload,
        identity,
        provider=provider,
        record_id=record_id,
        retrieved_at=retrieved_at,
    )
    payload["schema_version"] = max(int(payload.get("schema_version", 1)), 2)
    payload["checked_at"] = retrieved_at

    normalized = payload.get("bibliographic_identity", {})
    if not isinstance(normalized, dict):
        raise RuntimeError("bibliographic_identity is not an object")
    citation_path = item / "metadata" / "citation.bib"
    citation = make_bibtex(normalized, str(payload.get("key", item.name)))
    write_bytes_atomic(citation_path, citation.encode("utf-8"))
    resources = payload.setdefault("resources", {})
    if not isinstance(resources, dict):
        raise RuntimeError("resources is not an object")
    resources["citation"] = {
        "status": "generated",
        "path": citation_path.relative_to(root).as_posix(),
        "sha256": sha256(citation_path),
        "bytes": citation_path.stat().st_size,
    }
    write_json_atomic(item / "item.json", payload)
    catalog = refresh_catalog(root)
    audit_result = audit(root)
    return {
        "status": "saved",
        "provider": provider,
        "record_id": record_id,
        "item": item.relative_to(root).as_posix(),
        "bibliographic_identity": normalized,
        "new_conflicts": conflicts,
        "catalog": catalog,
        "audit": audit_result,
    }


def fetch_zbmath(
    *,
    kind: str,
    value: str,
    root: Path,
    item_argument: Path | None = None,
    force: bool = False,
    downloader: Downloader = curl_get,
) -> dict[str, object]:
    item, payload = resolve_item(root, kind, value, item_argument)
    if not force:
        identity = payload.get("bibliographic_identity", {})
        identity = identity if isinstance(identity, dict) else {}
        same_doi = False
        if kind == "doi" and isinstance(identity.get("doi"), str):
            try:
                same_doi = normalize_doi(str(identity["doi"])) == normalize_doi(value)
            except ValueError:
                pass
        same_zbmath = False
        if kind == "zbmath":
            wanted = normalize_zbmath_id(value).casefold()
            known = {
                str(identity.get("zbmath_id", "")).casefold(),
                str(identity.get("zbl_number", "")).casefold(),
            }
            same_zbmath = wanted in known
        same_query = (
            same_zbmath
            or same_doi
            or (
                kind == "arxiv"
                and isinstance(identity.get("arxiv_id"), str)
                and base_arxiv(str(identity["arxiv_id"])).casefold() == base_arxiv(value).casefold()
            )
        )
        if same_query:
            cached = cached_result(payload, root=root, item=item, provider="zbmath")
            if cached is not None:
                return cached
    if kind == "zbmath":
        record, response = zbmath_document(value, downloader)
    else:
        records, response = zbmath_search(kind, value, downloader)
        matches = exact_matches(records, kind, value)
        if not matches:
            return {
                "status": "no-exact-match",
                "provider": "zbmath",
                "query": {kind: value},
                "candidates": [candidate_summary(record) for record in records],
            }
        if len(matches) > 1:
            return {
                "status": "ambiguous",
                "provider": "zbmath",
                "query": {kind: value},
                "candidates": [candidate_summary(record) for record in matches],
            }
        record = matches[0]
    record_id = str(record.get("id") or record.get("identifier") or value)
    return save_result(
        root=root,
        item=item,
        payload=payload,
        provider="zbmath",
        record_id=record_id,
        response=response,
        raw_name=f"zbmath-{slugify(record_id)}.json",
        identity=normalize_zbmath_record(record),
    )


def fetch_mathscinet(
    *,
    mr_number: str,
    root: Path,
    item_argument: Path | None = None,
    cookie: str | None = None,
    force: bool = False,
    downloader: Downloader = curl_get,
) -> dict[str, object]:
    normalized_mr = normalize_mr(mr_number)
    item, payload = resolve_item(root, "mr", normalized_mr, item_argument)
    if not force:
        cached = cached_result(
            payload,
            root=root,
            item=item,
            provider="mathscinet",
            record_id=normalized_mr,
        )
        if cached is not None:
            return cached
    text, response = mathscinet_bibtex(normalized_mr, cookie=cookie, downloader=downloader)
    return save_result(
        root=root,
        item=item,
        payload=payload,
        provider="mathscinet",
        record_id=normalized_mr,
        response=response,
        raw_name=f"mathscinet-{normalized_mr}.bib",
        identity=normalize_mathscinet_bibtex(text, normalized_mr),
    )


def candidate_summary(record: dict[str, object]) -> dict[str, object]:
    normalized = normalize_zbmath_record(record)
    return {
        "zbmath_id": normalized.get("zbmath_id"),
        "zbl_number": normalized.get("zbl_number"),
        "authors": normalized.get("authors"),
        "title": normalized.get("title"),
        "year": normalized.get("year"),
        "doi": normalized.get("doi"),
        "arxiv_id": normalized.get("arxiv_id"),
    }


def require_zbmath_terms(accepted: bool) -> None:
    if not accepted and os.environ.get("ZBMATH_API_TERMS_ACCEPTED") != "1":
        raise RuntimeError(
            "zbMATH access requires accepting its API terms; read "
            f"{ZBMATH_TERMS} and pass --accept-zbmath-terms or set "
            "ZBMATH_API_TERMS_ACCEPTED=1"
        )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Fetch provenance-aware bibliographic metadata from zbMATH or MathSciNet."
    )
    query = parser.add_mutually_exclusive_group(required=True)
    query.add_argument("--doi")
    query.add_argument("--arxiv")
    query.add_argument("--zbmath-id")
    query.add_argument("--citation", help="show fuzzy zbMATH candidates without saving")
    query.add_argument("--mr", help="fetch MathSciNet BibTeX for a known MR number")
    parser.add_argument("--root", type=Path, default=Path("references"))
    parser.add_argument("--item", type=Path, help="enrich an existing item directory or item.json")
    parser.add_argument(
        "--force", action="store_true", help="refresh an existing provider response"
    )
    parser.add_argument("--accept-zbmath-terms", action="store_true")
    parser.add_argument("--max-candidates", type=int, default=5)
    parser.add_argument(
        "--mathscinet-cookie-env",
        default="MATHSCINET_COOKIE",
        help="environment variable containing an optional MathSciNet session cookie",
    )
    args = parser.parse_args()

    try:
        if args.mr:
            result = fetch_mathscinet(
                mr_number=args.mr,
                root=args.root,
                item_argument=args.item,
                cookie=os.environ.get(args.mathscinet_cookie_env),
                force=args.force,
            )
        elif args.citation:
            require_zbmath_terms(args.accept_zbmath_terms)
            candidates, _response = citation_candidates(
                args.citation, limit=args.max_candidates
            )
            result = {
                "status": "candidates-only",
                "provider": "zbmath-citation-matcher",
                "query": args.citation,
                "candidates": candidates,
                "next_step": "verify a candidate, then rerun with --zbmath-id",
            }
        else:
            require_zbmath_terms(args.accept_zbmath_terms)
            if args.doi:
                kind, value = "doi", args.doi
            elif args.arxiv:
                kind, value = "arxiv", args.arxiv
            else:
                kind, value = "zbmath", args.zbmath_id
            result = fetch_zbmath(
                kind=kind,
                value=value,
                root=args.root,
                item_argument=args.item,
                force=args.force,
            )
        print(json.dumps(result, indent=2, ensure_ascii=False))
        if result.get("status") in {"ambiguous", "no-exact-match"}:
            raise SystemExit(2)
    except (RuntimeError, ValueError) as error:
        print(
            json.dumps({"status": "error", "error": str(error)}, ensure_ascii=False),
            file=sys.stderr,
        )
        raise SystemExit(1) from error


if __name__ == "__main__":
    main()
