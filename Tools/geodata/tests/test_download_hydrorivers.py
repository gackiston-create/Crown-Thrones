#!/usr/bin/env python3
"""Tests for safe HydroRIVERS archive extraction."""

from __future__ import annotations

import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "Tools" / "geodata"))

from download_hydrorivers import safe_extract_shapefile_bundle  # noqa: E402


class HydroRIVERSDownloadTests(unittest.TestCase):
    def test_extracts_complete_shapefile_bundle(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive = root / "hydrorivers.zip"
            with zipfile.ZipFile(archive, "w") as bundle:
                for extension in (".shp", ".shx", ".dbf", ".prj"):
                    bundle.writestr("source/HydroRIVERS" + extension, b"test")
                bundle.writestr("source/readme.txt", b"not extracted")

            extracted = safe_extract_shapefile_bundle(archive, root / "out")
            self.assertEqual(len(extracted), 1)
            self.assertEqual(extracted[0].suffix, ".shp")
            self.assertTrue(extracted[0].with_suffix(".shx").is_file())
            self.assertTrue(extracted[0].with_suffix(".dbf").is_file())
            self.assertTrue(extracted[0].with_suffix(".prj").is_file())
            self.assertFalse((root / "out/source/readme.txt").exists())

    def test_rejects_archive_path_traversal(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive = root / "unsafe.zip"
            with zipfile.ZipFile(archive, "w") as bundle:
                bundle.writestr("../escape.shp", b"bad")
            with self.assertRaisesRegex(ValueError, "unsafe archive member"):
                safe_extract_shapefile_bundle(archive, root / "out")

    def test_rejects_incomplete_shapefile_bundle(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive = root / "incomplete.zip"
            with zipfile.ZipFile(archive, "w") as bundle:
                bundle.writestr("HydroRIVERS.shp", b"geometry")
            with self.assertRaisesRegex(RuntimeError, "incomplete"):
                safe_extract_shapefile_bundle(archive, root / "out")


if __name__ == "__main__":
    unittest.main()
