from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tools.fetch_bibliography import (
    HttpResponse,
    exact_matches,
    fetch_mathscinet,
    fetch_zbmath,
    normalize_arxiv,
    normalize_doi,
    normalize_mathscinet_bibtex,
    normalize_mr,
    normalize_zbmath_id,
)
from tools.reference_catalog import audit


ZBMATH_RECORD = {
    "id": 6383667,
    "identifier": "1306.11073",
    "contributors": {"authors": [{"name": "Maynard, James"}]},
    "title": {"title": "Small gaps between primes", "subtitle": None},
    "year": "2015",
    "links": [
        {"type": "doi", "identifier": "10.4007/annals.2015.181.1.7"},
        {"type": "arxiv", "identifier": "1311.4600"},
    ],
    "msc": [{"code": "11N05"}, {"code": "11N36"}],
    "source": {
        "pages": "383-413",
        "source": "Ann. Math. (2) 181, No. 1, 383-413 (2015).",
        "series": [
            {
                "title": "Annals of Mathematics. Second Series",
                "volume": "181",
                "issue": "1",
                "publisher": "Princeton University",
                "year": "2015",
            }
        ],
        "book": [],
    },
}


MATHSCINET_BIBTEX = """@article {MR0728205,
    AUTHOR = {Test, Alice and Example, Bob},
     TITLE = {A {Nested} title},
   JOURNAL = {Example Journal},
    VOLUME = {12},
      YEAR = {1984},
     PAGES = {1--20},
       DOI = {10.1000/example},
  MRNUMBER = {728205},
}
"""


class FetchBibliographyTests(unittest.TestCase):
    def response(self, body: bytes, url: str = "https://example.test/record") -> HttpResponse:
        return HttpResponse(body, url, url, 200, {"content-type": "application/json"})

    def test_identifier_normalization_and_exact_matching(self) -> None:
        self.assertEqual(normalize_doi("https://doi.org/10.1000/ABC."), "10.1000/abc")
        self.assertEqual(normalize_arxiv("arXiv:1311.4600v2"), "1311.4600v2")
        self.assertEqual(normalize_mr("MR728205 (85j:35124)"), "MR0728205")
        self.assertEqual(normalize_zbmath_id("Zbl 1306.11073"), "1306.11073")
        self.assertEqual(
            exact_matches([ZBMATH_RECORD], "doi", "10.4007/ANNALS.2015.181.1.7"),
            [ZBMATH_RECORD],
        )
        self.assertEqual(exact_matches([ZBMATH_RECORD], "arxiv", "1311.4600v3"), [ZBMATH_RECORD])

    def test_zbmath_fetch_saves_raw_response_identity_bibtex_and_catalog(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_raw:
            root = Path(temporary_raw) / "references"
            raw = json.dumps({"result": [ZBMATH_RECORD], "status": {"status_code": 200}}).encode()

            def downloader(url: str, _accept: str, _cookie: str | None) -> HttpResponse:
                return self.response(raw, url)

            result = fetch_zbmath(
                kind="doi",
                value="10.4007/annals.2015.181.1.7",
                root=root,
                downloader=downloader,
            )
            self.assertEqual(result["status"], "saved")
            item = root / str(result["item"])
            payload = json.loads((item / "item.json").read_text(encoding="utf-8"))
            identity = payload["bibliographic_identity"]
            self.assertEqual(identity["authors"], ["Maynard, James"])
            self.assertEqual(identity["zbmath_id"], "6383667")
            self.assertEqual(identity["msc"], ["11N05", "11N36"])
            self.assertTrue((item / "metadata/zbmath-6383667.json").is_file())
            self.assertIn("Small gaps between primes", (item / "metadata/citation.bib").read_text())
            self.assertEqual(audit(root), {"status": "ok", "items": 1})

            def fail_downloader(_url: str, _accept: str, _cookie: str | None) -> HttpResponse:
                raise AssertionError("cached fetch made a network request")

            cached = fetch_zbmath(
                kind="doi",
                value="10.4007/annals.2015.181.1.7",
                root=root,
                downloader=fail_downloader,
            )
            self.assertEqual(cached["status"], "cached")

    def test_existing_manual_value_is_preserved_and_conflict_recorded(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_raw:
            root = Path(temporary_raw) / "references"
            item = root / "items/papers/manual"
            item.mkdir(parents=True)
            (item / "item.json").write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "id": "paper:manual",
                        "kind": "paper",
                        "key": "manual",
                        "item_path": "items/papers/manual",
                        "checked_at": "2026-01-01T00:00:00+00:00",
                        "bibliographic_identity": {"title": "Owner checked title"},
                        "resources": {},
                    }
                ),
                encoding="utf-8",
            )
            raw = json.dumps({"result": ZBMATH_RECORD}).encode()

            def downloader(url: str, _accept: str, _cookie: str | None) -> HttpResponse:
                return self.response(raw, url)

            result = fetch_zbmath(
                kind="zbmath",
                value="6383667",
                root=root,
                item_argument=Path("items/papers/manual"),
                downloader=downloader,
            )
            payload = json.loads((item / "item.json").read_text(encoding="utf-8"))
            self.assertEqual(payload["bibliographic_identity"]["title"], "Owner checked title")
            self.assertEqual(result["new_conflicts"][0]["field"], "title")

    def test_mathscinet_bibtex_is_parsed_and_saved_without_recording_cookie(self) -> None:
        normalized = normalize_mathscinet_bibtex(MATHSCINET_BIBTEX, "MR728205")
        self.assertEqual(normalized["title"], "A {Nested} title")
        self.assertEqual(normalized["authors"], ["Test, Alice", "Example, Bob"])

        with tempfile.TemporaryDirectory() as temporary_raw:
            root = Path(temporary_raw) / "references"

            def downloader(url: str, _accept: str, cookie: str | None) -> HttpResponse:
                self.assertEqual(cookie, "secret-session=value")
                return self.response(MATHSCINET_BIBTEX.encode(), url)

            result = fetch_mathscinet(
                mr_number="728205",
                root=root,
                cookie="secret-session=value",
                downloader=downloader,
            )
            item = root / str(result["item"])
            payload_text = (item / "item.json").read_text(encoding="utf-8")
            self.assertNotIn("secret-session", payload_text)
            payload = json.loads(payload_text)
            self.assertEqual(payload["bibliographic_identity"]["mr_number"], "MR0728205")

    def test_metadata_source_hash_is_audited(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_raw:
            root = Path(temporary_raw) / "references"
            raw = json.dumps({"result": ZBMATH_RECORD}).encode()

            def downloader(url: str, _accept: str, _cookie: str | None) -> HttpResponse:
                return self.response(raw, url)

            result = fetch_zbmath(kind="zbmath", value="6383667", root=root, downloader=downloader)
            item = root / str(result["item"])
            (item / "metadata/zbmath-6383667.json").write_text("changed", encoding="utf-8")
            with self.assertRaises(RuntimeError):
                audit(root)


if __name__ == "__main__":
    unittest.main()
