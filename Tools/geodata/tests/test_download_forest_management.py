#!/usr/bin/env python3
"""Tests for the forest-management source manifest helpers."""

from __future__ import annotations

import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "Tools" / "geodata"))

from download_forest_management import CLASS_POLICY, hash_file  # noqa: E402


class ForestManagementDownloadTests(unittest.TestCase):
    def test_hash_file_returns_sha256_and_md5(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "forest.tif"
            payload = b"forest-management-test"
            path.write_bytes(payload)
            sha256, md5 = hash_file(path)
            self.assertEqual(sha256, hashlib.sha256(payload).hexdigest())
            self.assertEqual(md5, hashlib.md5(payload).hexdigest())

    def test_only_unmanaged_natural_forest_is_accepted(self) -> None:
        self.assertIn("accepted", CLASS_POLICY["11"])
        for class_id in ("20", "31", "32", "33", "40", "50", "53", "100"):
            self.assertIn("excluded", CLASS_POLICY[class_id])


if __name__ == "__main__":
    unittest.main()
