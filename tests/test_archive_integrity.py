"""Offline regression checks for archival integrity and catalog freshness."""
import gzip
import json
from pathlib import Path
import tempfile
import unittest

from tools import reference_catalog as catalog
from tools.fetch_arxiv import fetch


class ArchiveIntegrityTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "references"
        self.source = b"\\documentclass{article}\n"
        self.content_type = "application/octet-stream"
        result = self.fetch()
        self.item = self.root / result["item"]
        self.meta = self.item / "item.json"
        self.index = self.root / "CATALOG.json"

    def download(self, url, destination, headers):
        destination.write_bytes(self.source)
        return {"headers": {"content-type": self.content_type}}

    def fetch(self, force=False):
        return fetch("2099.00001v1", root=self.root, want_pdf=False,
                     force=force, downloader=self.download)

    def contents(self):
        return {p.relative_to(self.root): p.read_bytes()
                for p in self.root.rglob("*") if p.is_file()}

    def test_invalid_source_preserves_item_and_index(self):
        before = self.contents()
        for data in (b"", b" \n", b"Server error", b"<!DOCTYPE html><title>\\alpha</title>",
                     b"\x00binary\\command", gzip.compress(b""), gzip.compress(b"<html>\\a")):
            self.source = data
            with self.subTest(data=data), self.assertRaises(RuntimeError):
                self.fetch(force=True)
            self.assertEqual(before, self.contents())
        self.source = b"\\bye"
        self.content_type = "text/html; charset=UTF-8"
        with self.assertRaises(RuntimeError):
            self.fetch(force=True)
        self.assertEqual(before, self.contents())

    def test_plain_tex_and_gzip_remain_supported(self):
        self.source = gzip.compress(b"% comment\n\\input macros\n\\bye\n")
        self.fetch(force=True)
        self.assertEqual(catalog.audit(self.root)["status"], "ok")

    def test_missing_and_malformed_hash(self):
        for value in (None, "", False, "f"*63):
            meta = json.loads(self.meta.read_text())
            resource = meta["resources"]["source"]
            if value is None:
                resource.pop("sha256")
            else:
                resource["sha256"] = value
            self.meta.write_text(json.dumps(meta))
            before = self.contents()
            with self.subTest(value=value), self.assertRaisesRegex(RuntimeError, "SHA-256"):
                catalog.audit(self.root)
            with self.assertRaises(RuntimeError):
                self.fetch()
            self.assertEqual(before, self.contents())

    def test_identity_changes_require_catalog_refresh(self):
        meta = json.loads(self.meta.read_text())
        meta["bibliographic_identity"] = {"title": "Changed", "exact_version": "v2"}
        self.meta.write_text(json.dumps(meta))
        with self.assertRaisesRegex(RuntimeError, "stale"):
            catalog.audit(self.root)
        with self.assertRaisesRegex(RuntimeError, "stale"):
            catalog.audit_items(self.root, [self.item])
        catalog.refresh_catalog(self.root)
        self.assertEqual(catalog.audit(self.root)["status"], "ok")

    def test_malformed_index_cannot_pass_audit(self):
        for data in ({}, {"schema_version": 2, "items": [None]}, []):
            self.index.write_text(json.dumps(data))
            with self.assertRaisesRegex(RuntimeError, "stale"):
                catalog.audit(self.root)
