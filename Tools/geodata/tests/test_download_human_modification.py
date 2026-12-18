#!/usr/bin/env python3
"""Tests for remote GHM v3 source manifest metadata."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "Tools" / "geodata"))

from download_human_modification import FILE_NAME, select_file  # noqa: E402


class HumanModificationSourceTests(unittest.TestCase):
    def test_selects_global_all_threats_2022_cog(self) -> None:
        record = {
            "files": [
                {
                    "key": "HMv20240801_2022s_AG_300.tif",
                    "size": 123,
                    "checksum": "md5:abc",
                    "links": {"content": "https://zenodo.org/ag"},
                },
                {
                    "key": FILE_NAME,
                    "size": 9_300_000_000,
                    "checksum": "md5:0123456789abcdef0123456789abcdef",
                    "links": {"content": "https://zenodo.org/ghm-content"},
                },
            ]
        }
        selected = select_file(record)
        self.assertEqual(selected["name"], FILE_NAME)
        self.assertEqual(selected["url"], "https://zenodo.org/ghm-content")
        self.assertEqual(selected["size"], 9_300_000_000)
        self.assertEqual(selected["md5"], "0123456789abcdef0123456789abcdef")

    def test_accepts_zenodo_download_link_when_content_link_is_absent(self) -> None:
        selected = select_file({
            "files": [{
                "key": FILE_NAME,
                "size": 9_300_000_000,
                "checksum": "md5:0123456789abcdef0123456789abcdef",
                "links": {"download": "https://zenodo.org/ghm-download"},
            }]
        })
        self.assertEqual(selected["url"], "https://zenodo.org/ghm-download")

    def test_builds_public_record_download_url_when_links_are_missing(self) -> None:
        selected = select_file({
            "files": [{
                "key": FILE_NAME,
                "size": 9_300_000_000,
                "checksum": "md5:0123456789abcdef0123456789abcdef",
                "links": {},
            }]
        })
        self.assertEqual(
            selected["url"],
            f"https://zenodo.org/records/14502573/files/{FILE_NAME}?download=1",
        )

    def test_rejects_missing_or_ambiguous_source(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "found 0"):
            select_file({"files": []})
        with self.assertRaisesRegex(RuntimeError, "found 2"):
            select_file({"files": [{"key": FILE_NAME}, {"key": FILE_NAME}]})

    def test_rejects_source_without_remote_integrity_metadata(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "MD5"):
            select_file({
                "files": [{
                    "key": FILE_NAME,
                    "size": 10,
                    "checksum": "sha256:abc",
                    "links": {"content": "https://zenodo.org/ghm"},
                }]
            })


if __name__ == "__main__":
    unittest.main()
