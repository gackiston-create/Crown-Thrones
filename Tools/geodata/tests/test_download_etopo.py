#!/usr/bin/env python3
"""Tests for global ETOPO source metadata validation."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

import rasterio
from rasterio.transform import from_origin

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "Tools" / "geodata"))

from download_etopo_global import (  # noqa: E402
    ATTRIBUTION,
    LICENSE,
    SOURCE_URL,
    validate_geotiff,
)


class EtopoGlobalSourceTests(unittest.TestCase):
    def test_source_metadata_uses_global_60_second_cc0_product(self) -> None:
        self.assertIn("/60s/", SOURCE_URL)
        self.assertIn("ETOPO_2022_v1_60s", SOURCE_URL)
        self.assertIn("NOAA", ATTRIBUTION)
        self.assertEqual(LICENSE, "CC0 1.0 Universal")

    def test_global_geotiff_metadata_is_accepted(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "global.tif"
            with rasterio.open(
                path,
                "w",
                driver="GTiff",
                width=21600,
                height=10800,
                count=1,
                dtype="float32",
                crs="EPSG:4326+3855",
                transform=from_origin(-180.0, 90.0, 1.0 / 60.0, 1.0 / 60.0),
                nodata=-99999,
                tiled=True,
                compress="deflate",
            ):
                pass

            metadata = validate_geotiff(path)
            self.assertEqual(metadata["crs"], "EPSG:9518")
            self.assertEqual(metadata["width"], 21600)
            self.assertEqual(metadata["height"], 10800)

    def test_regional_geotiff_is_rejected_as_global_source(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "regional.tif"
            with rasterio.open(
                path,
                "w",
                driver="GTiff",
                width=64,
                height=64,
                count=1,
                dtype="float32",
                crs="EPSG:4326+3855",
                transform=from_origin(0.0, 1.0, 1.0 / 60.0, 1.0 / 60.0),
            ):
                pass

            with self.assertRaisesRegex(ValueError, "full world"):
                validate_geotiff(path)


if __name__ == "__main__":
    unittest.main()
