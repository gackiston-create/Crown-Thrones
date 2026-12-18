#!/usr/bin/env python3
"""Tests for safe HydroRIVERS File Geodatabase extraction."""

from __future__ import annotations

import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "Tools" / "geodata"))

from download_hydrorivers_gdb import safe_extract_geodatabase  # noqa: E402


class HydroRIVERSGeodatabaseTests(unittest.TestCase):
    def test_extracts_file_geodatabase_members(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive = root / "hydrorivers-gdb.zip"
            with zipfile.ZipFile(archive, "w") as bundle:
                bundle.writestr(
                    "HydroRIVERS_v10.gdb/a00000001.gdbtable",
                    b"table-data",
                )
                bundle.writestr(
                    "HydroRIVERS_v10.gdb/a00000001.gdbtablx",
                    b"index-data",
                )
                bundle.writestr(
                    "HydroRIVERS_v10.gdb/timestamps",
                    b"metadata",
                )
            geodatabase = safe_extract_geodatabase(archive, root / "out")
            self.assertEqual(geodatabase.name, "HydroRIVERS_v10.gdb")
            self.assertTrue((geodatabase / "a00000001.gdbtable").is_file())
            self.assertTrue((geodatabase / "a00000001.gdbtablx").is_file())

    def test_rejects_file_geodatabase_path_traversal(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive = root / "unsafe.zip"
            with zipfile.ZipFile(archive, "w") as bundle:
                bundle.writestr("../escape.gdb/a.gdbtable", b"bad")
            with self.assertRaisesRegex(ValueError, "unsafe archive member"):
                safe_extract_geodatabase(archive, root / "out")

    def test_rejects_archive_without_geodatabase_tables(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive = root / "not-gdb.zip"
            with zipfile.ZipFile(archive, "w") as bundle:
                bundle.writestr("readme.txt", b"not a geodatabase")
            with self.assertRaisesRegex(RuntimeError, "no File Geodatabase"):
                safe_extract_geodatabase(archive, root / "out")


if __name__ == "__main__":
    unittest.main()
