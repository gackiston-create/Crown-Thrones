#!/usr/bin/env python3
"""Tests for GLWD v2 source selection and extraction."""

from __future__ import annotations

import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "Tools" / "geodata"))

from download_glwd import CLASS_POLICY, extract_main_class, select_combined_geotiff_file  # noqa: E402


class GLWDDownloadTests(unittest.TestCase):
    def test_selects_combined_classes_geotiff_archive(self) -> None:
        article = {
            "files": [
                {"name": "GLWD_v2_0_area_by_class_ha_GeoTIFF.zip"},
                {"name": "GLWD_v2_0_combined_classes_tif.zip", "download_url": "https://example.test/glwd.zip"},
            ]
        }
        selected = select_combined_geotiff_file(article)
        self.assertEqual(selected["name"], "GLWD_v2_0_combined_classes_tif.zip")

    def test_uncertain_salt_pan_class_is_excluded(self) -> None:
        self.assertIn("excluded", CLASS_POLICY["32"])
        self.assertIn("natural wetland", CLASS_POLICY["29-31"])

    def test_reuses_verified_cached_main_class_raster(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive_path = root / "glwd.zip"
            destination = root / "GLWD_v2_0_main_class.tif"
            expected = b"main-class-raster"
            with zipfile.ZipFile(archive_path, "w") as archive:
                archive.writestr("GLWD_v2_0_main_class.tif", expected)
            destination.write_bytes(expected)
            extracted = extract_main_class(archive_path, root)
            self.assertEqual(extracted.read_bytes(), expected)

    def test_extracts_only_main_class_raster(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive_path = root / "glwd.zip"
            with zipfile.ZipFile(archive_path, "w") as archive:
                archive.writestr(
                    "GLWD_v2_0_main_class.tif",
                    b"main-class-raster",
                )
                archive.writestr(
                    "GLWD_v2_0_main_class_50pct.tif",
                    b"alternate-main-class-raster",
                )
            extracted = extract_main_class(archive_path, root)
            self.assertEqual(extracted.name, "GLWD_v2_0_main_class.tif")
            self.assertEqual(extracted.read_bytes(), b"main-class-raster")


if __name__ == "__main__":
    unittest.main()
