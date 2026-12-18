#!/usr/bin/env python3
"""Integration tests for GeoTIFF-to-RGHT terrain generation."""

from __future__ import annotations

import json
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

from generate_tiles import (  # noqa: E402
    HEADER,
    build_tiles,
    resolve_sources,
    validate_source_surface_types,
)
from validate_manifest import validate  # noqa: E402


class GenerateTilesTests(unittest.TestCase):
    def test_known_dsm_source_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            source_dir = Path(temporary)
            raster = source_dir / "copernicus.tif"
            raster.touch()
            (source_dir / "copernicus-source-manifest.json").write_text(
                json.dumps({"datasetType": "DSM"}),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "refusing DSM source"):
                validate_source_surface_types([raster])

    def test_verified_dtm_source_is_allowed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            source_dir = Path(temporary)
            raster = source_dir / "etopo.tif"
            raster.touch()
            (source_dir / "etopo-source-manifest.json").write_text(
                json.dumps({"datasetType": "DTM"}),
                encoding="utf-8",
            )
            validate_source_surface_types([raster])

    def test_explicit_source_priority_is_preserved(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            base = root / "z-global-base.tif"
            detail = root / "a-regional-detail.tif"
            base.touch()
            detail.touch()

            sources = resolve_sources([str(base), str(detail)])
            self.assertEqual(sources, [base.resolve(), detail.resolve()])

    def test_multiple_geotiffs_generate_valid_rght_and_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source_dir = root / "source-dem"
            source_dir.mkdir()
            output_path = root / "output"

            # Two adjacent geographic rasters form one continuous source area.
            rows, columns = 64, 128
            values = np.linspace(
                -250.0, 3200.0, rows * columns, dtype=np.float32
            ).reshape(rows, columns)

            for name, start_column, end_column, west in (
                ("west.tif", 0, columns // 2, -180.0),
                ("east.tif", columns // 2, columns, 0.0),
            ):
                tile_path = source_dir / name
                with rasterio.open(
                    tile_path,
                    "w",
                    driver="GTiff",
                    width=columns // 2,
                    height=rows,
                    count=1,
                    dtype="float32",
                    crs="EPSG:4326+3855",
                    transform=from_origin(
                        west, 85.0, 180.0 / (columns // 2), 170.0 / rows
                    ),
                    nodata=-9999.0,
                ) as dataset:
                    dataset.write(values[:, start_column:end_column], 1)

            args = Namespace(
                input=str(source_dir),
                output=str(output_path),
                dataset_id="synthetic-integration-test",
                vertical_datum="EGM2008",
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
            self.assertEqual(len(manifest["sourceDatasets"]), 2)
            self.assertEqual(validate(manifest_path, verify_files=True), [])

            decoded_tiles = {}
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
                decoded_tiles[(record["z"], record["x"], record["y"])] = samples.reshape(height, width)
                finite = samples[np.isfinite(samples)]
                self.assertGreater(finite.size, 0)
                self.assertAlmostEqual(float(finite.min()), minimum, places=3)
                self.assertAlmostEqual(float(finite.max()), maximum, places=3)
                self.assertEqual(len(record["checksum"]), 64)

            west = decoded_tiles[(1, 0, 0)]
            east = decoded_tiles[(1, 1, 0)]
            np.testing.assert_allclose(
                west[:, -1], east[:, 0], rtol=0.0, atol=1e-3, equal_nan=True
            )


if __name__ == "__main__":
    unittest.main()
