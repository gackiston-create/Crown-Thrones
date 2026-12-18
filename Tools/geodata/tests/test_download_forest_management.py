#!/usr/bin/env python3
"""Tests for the forest-management source manifest helpers."""

from __future__ import annotations

import hashlib
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "Tools" / "geodata"))

from download_forest_management import (  # noqa: E402
    CLASS_POLICY,
    download_file,
    hash_file,
)


class FakeResponse:
    def __init__(self, status: int, headers: dict[str, str], payload: bytes) -> None:
        self.status = status
        self.headers = headers
        self.payload = payload
        self.read_once = False

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        return None

    def read(self, size: int = -1) -> bytes:
        if self.read_once:
            return b""
        self.read_once = True
        return self.payload


class ForestManagementDownloadTests(unittest.TestCase):
    def test_hash_file_returns_sha256_and_md5(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "forest.tif"
            payload = b"forest-management-test"
            path.write_bytes(payload)
            sha256, md5 = hash_file(path)
            self.assertEqual(sha256, hashlib.sha256(payload).hexdigest())
            self.assertEqual(md5, hashlib.md5(payload).hexdigest())

    def test_download_resumes_after_short_http_response(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary) / "forest.tif"
            payload = b"global-forest-map"
            first = FakeResponse(
                200,
                {"Content-Length": "6"},
                payload[:6],
            )
            second = FakeResponse(
                206,
                {
                    "Content-Length": str(len(payload) - 6),
                    "Content-Range": f"bytes 6-{len(payload) - 1}/{len(payload)}",
                },
                payload[6:],
            )
            expected_md5 = hashlib.md5(payload).hexdigest()
            with patch(
                "download_forest_management.urllib.request.urlopen",
                side_effect=[first, second],
            ), patch("download_forest_management.time.sleep"):
                sha256, md5 = download_file(
                    "https://example.test/forest.tif",
                    destination,
                    len(payload),
                    expected_md5,
                )

            self.assertEqual(destination.read_bytes(), payload)
            self.assertEqual(sha256, hashlib.sha256(payload).hexdigest())
            self.assertEqual(md5, expected_md5)

    def test_only_unmanaged_natural_forest_is_accepted(self) -> None:
        self.assertIn("accepted", CLASS_POLICY["11"])
        for class_id in ("20", "31", "32", "33", "40", "50", "53", "100"):
            self.assertIn("excluded", CLASS_POLICY[class_id])


if __name__ == "__main__":
    unittest.main()
