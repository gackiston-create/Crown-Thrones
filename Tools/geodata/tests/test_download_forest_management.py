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
    get_download_url,
    get_record_file,
    hash_file,
    select_record_file,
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
    def test_zenodo_metadata_retries_transient_gateway_error(self) -> None:
        record = {
            "files": [
                {
                    "key": "global_forest_management_2020_100m_v1.tif",
                    "size": 1234,
                    "checksum": "md5:abc",
                    "links": {"content": "https://example.test/forest.tif"},
                }
            ]
        }
        gateway_error = __import__("urllib.error", fromlist=["HTTPError"]).HTTPError(
            "https://zenodo.org/api/records/20396072",
            504,
            "Gateway Time-out",
            {},
            None,
        )
        response = FakeResponse(
            200,
            {"Content-Type": "application/json"},
            __import__("json").dumps(record).encode("utf-8"),
        )
        with patch(
            "download_forest_management.urllib.request.urlopen",
            side_effect=[gateway_error, response],
        ) as open_url, patch("download_forest_management.time.sleep") as sleep:
            selected = get_record_file()

        self.assertEqual(selected["size"], 1234)
        self.assertEqual(open_url.call_count, 2)
        sleep.assert_called_once_with(5)

    def test_download_url_uses_zenodo_content_endpoint(self) -> None:
        self.assertEqual(
            get_download_url({"links": {"self": "https://example.test/metadata"}}),
            "https://zenodo.org/api/records/20396072/files/"
            "global_forest_management_2020_100m_v1.tif/content",
        )
        self.assertEqual(
            get_download_url({"links": {"content": "https://example.test/content"}}),
            "https://example.test/content",
        )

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

    def test_selects_100m_forest_file_when_version_suffix_differs(self) -> None:
        record = {
            "files": [
                {"key": "readme.pdf"},
                {
                    "key": "global_forest_management_2020_100m_v1.0.tif",
                    "size": 1234,
                    "checksum": "md5:abc",
                },
            ]
        }
        selected = select_record_file(record)
        self.assertEqual(selected["size"], 1234)

    def test_rejects_ambiguous_forest_rasters(self) -> None:
        record = {
            "files": [
                {"key": "global_forest_management_2020_100m_part1.tif"},
                {"key": "global_forest_management_2020_100m_part2.tif"},
            ]
        }
        with self.assertRaisesRegex(RuntimeError, "Candidates=2"):
            select_record_file(record)

    def test_only_unmanaged_natural_forest_is_accepted(self) -> None:
        self.assertIn("accepted", CLASS_POLICY["11"])
        for class_id in ("20", "31", "32", "33", "40", "50", "53", "100"):
            self.assertIn("excluded", CLASS_POLICY[class_id])


if __name__ == "__main__":
    unittest.main()
