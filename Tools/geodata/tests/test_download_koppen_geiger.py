#!/usr/bin/env python3
"""Tests for Köppen-Geiger climate source manifest."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "Tools" / "geodata"))

from download_koppen_geiger import SOURCE_URL, build  # noqa: E402


class KoppenGeigerManifestTests(unittest.TestCase):
    def test_manifest_records_source_period_license_and_remote_cog(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = build(Path(temporary))
            manifest = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(manifest["sourcePeriod"], "1991-2020")
            self.assertEqual(manifest["resolutionMetres"], 1000)
            self.assertEqual(
                manifest["sourceLicense"],
                "Creative Commons Attribution 4.0 International",
            )
            self.assertEqual(manifest["tiles"][0]["url"], SOURCE_URL)
            self.assertTrue(manifest["remoteOnly"])


if __name__ == "__main__":
    unittest.main()
