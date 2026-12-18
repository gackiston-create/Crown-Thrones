#!/usr/bin/env python3
"""Integration tests for GeoTIFF-to-RGHT terrain generation."""

from __future__ import annotations

import json
import struct
import sys
import tempfile
import unittest
import zlib
from argparse import Namespace
from pathlib import Path

import numpy as np
import rasterio
from rasterio.transform import from_origin

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "Tools" / "geodata"))

from generate_tiles import HEADER, build_tiles  # noqa: E402
from validate_manifest import validate  # noqa: E402


class GenerateTilesTests(unittest.TestCase):
    def test_geotiff_generates_valid_rght_and_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source_path = root / "synthetic-dem.tif"
            output_path = root / "output"

            # A small geographic DEM with a deterministic elevation gradient.
            rows, columns = 64, 128
            values = np.linspace(
                -250.0, 3200.0, rows * columns, dtype=np.float32
            ).reshape(rows, columns)

            with rasterio.open(
                source_path,
                "w",
                driver="GTiff",
                width=columns,
                height=rows,
                count=1,
                dtype="float32",
                crs="EPSG:4326",
                transform=from_origin(-180.0, 85.0, 360.0 / columns, 170.0 / rows),
                nodata=-9999.0,
            ) as dataset:
                dataset.write(values, 1)

            args = Namespace(
                input=str(source_path),
                output=str(output_path),
                dataset_id="synthetic-integration-test",
                vertical_datum="TEST_DATUM",
                zoom_min=0,
                zoom_max=1,
                resolution=17,
                vertical_unit_scale=1.0,
                resampling="bilinear",
                max_tiles=16,
                threads=1,
                overwrite=False,
            )

            manifest_path = build_tiles(args)
            self.assertTrue(manifest_path.is_file())
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            self.assertTrue(manifest["tiles"])
            self.assertEqual(validate(manifest_path), [])

            for record in manifest["tiles"]:
                tile_path = output_path / record["path"]
                self.assertTrue(tile_path.is_file())
                raw = tile_path.read_bytes()
                magic, version, flags, width, height, minimum, maximum, nodata, crc = (
                    HEADER.unpack(raw[: HEADER.size])
                )
                self.assertEqual(magic, b"RGHT")
                self.assertEqual(version, 1)
                self.assertEqual(flags, 1)
                self.assertEqual((width, height), (17, 17))
                self.assertTrue(np.isnan(nodata))

                payload = zlib.decompress(raw[HEADER.size :], wbits=-15)
                self.assertEqual(len(payload), width * height * 4)
                self.assertEqual(zlib.crc32(payload) & 0xFFFFFFFF, crc)

                samples = np.frombuffer(payload, dtype="<f4")
                finite = samples[np.isfinite(samples)]
                self.assertGreater(finite.size, 0)
                self.assertAlmostEqual(float(finite.min()), minimum, places=3)
                self.assertAlmostEqual(float(finite.max()), maximum, places=3)
                self.assertEqual(len(record["checksum"]), 64)


if __name__ == "__main__":
    unittest.main()
