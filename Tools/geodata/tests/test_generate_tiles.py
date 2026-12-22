#!/usr/bin/env python3
"""Integration tests for GeoTIFF-to-RGHT terrain generation."""

from __future__ import annotations

import hashlib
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
    harmonize_shared_edges,
    resolve_sources,
    validate_source_surface_types,
    write_rght_tile,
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


    def test_shared_edge_harmonization_reconciles_four_tile_corner(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)
            values = {
                (0, 0): 0.0,
                (1, 0): 10.0,
                (0, 1): 20.0,
                (1, 1): 30.0,
            }
            records = []
            for (x, y), value in values.items():
                relative = Path("tiles") / "1" / str(x) / f"{y}.rght"
                path = output / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                write_rght_tile(path, np.full((17, 17), value, dtype=np.float32), False)
                records.append({"z": 1, "x": x, "y": y, "path": relative.as_posix()})

            metrics = harmonize_shared_edges(records, output, blend_samples=2)

            decoded = {}
            for record in records:
                raw = (output / record["path"]).read_bytes()
                magic, version, flags, width, height, *_ = HEADER.unpack(raw[: HEADER.size])
                self.assertEqual((magic, version, flags, width, height), (b"RGHT", 1, 1, 17, 17))
                payload = zlib.decompress(raw[HEADER.size :], wbits=-15)
                decoded[(record["x"], record["y"])] = np.frombuffer(
                    payload, dtype="<f4"
                ).reshape(height, width).copy()

            nw, ne = decoded[(0, 0)], decoded[(1, 0)]
            sw, se = decoded[(0, 1)], decoded[(1, 1)]
            np.testing.assert_allclose(nw[:, -1], ne[:, 0], atol=1e-6)
            np.testing.assert_allclose(sw[:, -1], se[:, 0], atol=1e-6)
            np.testing.assert_allclose(nw[-1, :], sw[0, :], atol=1e-6)
            np.testing.assert_allclose(ne[-1, :], se[0, :], atol=1e-6)
            corners = [nw[-1, -1], ne[-1, 0], sw[0, -1], se[0, 0]]
            np.testing.assert_allclose(corners, [15.0] * 4, atol=1e-6)
            self.assertNotEqual(float(nw[-2, -1]), 0.0)
            self.assertNotEqual(float(ne[-2, 0]), 10.0)
            self.assertEqual(metrics["sharedEdges"], 6)
            self.assertEqual(metrics["eastWestEdges"], 2)
            self.assertEqual(metrics["northSouthEdges"], 2)
            self.assertEqual(metrics["antimeridianEdges"], 2)
            self.assertAlmostEqual(metrics["maximumRawMismatchMetres"], 20.0, places=5)
            self.assertEqual(metrics["maximumPostMismatchMetres"], 0.0)

    def test_antimeridian_shared_edge_is_harmonized(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)
            records = []
            for x, value in ((0, 0.0), (1, 10.0)):
                relative = Path("tiles") / "1" / str(x) / "0.rght"
                path = output / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                write_rght_tile(path, np.full((17, 17), value, dtype=np.float32), False)
                records.append({"z": 1, "x": x, "y": 0, "path": relative.as_posix()})

            metrics = harmonize_shared_edges(records, output, blend_samples=2)
            west = np.frombuffer(
                zlib.decompress((output / records[0]["path"]).read_bytes()[HEADER.size:], wbits=-15),
                dtype="<f4",
            ).reshape(17, 17)
            east = np.frombuffer(
                zlib.decompress((output / records[1]["path"]).read_bytes()[HEADER.size:], wbits=-15),
                dtype="<f4",
            ).reshape(17, 17)

            # Internal x=0 -> x=1 boundary and global +180/-180 wrap boundary.
            np.testing.assert_allclose(west[:, -1], east[:, 0], rtol=0.0, atol=1e-6)
            np.testing.assert_allclose(east[:, -1], west[:, 0], rtol=0.0, atol=1e-6)
            np.testing.assert_allclose(west[:, [0, -1]], 5.0, rtol=0.0, atol=1e-6)
            self.assertEqual(metrics["sharedEdges"], 2)
            self.assertEqual(metrics["eastWestEdges"], 1)
            self.assertEqual(metrics["northSouthEdges"], 0)
            self.assertEqual(metrics["antimeridianEdges"], 1)
            self.assertEqual(metrics["maximumPostMismatchMetres"], 0.0)

    def test_north_and_south_polar_rows_keep_global_east_west_continuity(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)
            records = []
            for y in (0, 3):
                for x in range(4):
                    relative = Path("tiles") / "2" / str(x) / f"{y}.rght"
                    path = output / relative
                    path.parent.mkdir(parents=True, exist_ok=True)
                    value = float((y * 10) + (x * 7))
                    write_rght_tile(path, np.full((17, 17), value, dtype=np.float32), False)
                    records.append({"z": 2, "x": x, "y": y, "path": relative.as_posix()})

            metrics = harmonize_shared_edges(records, output, blend_samples=2)
            decoded = {}
            for record in records:
                raw = (output / record["path"]).read_bytes()
                payload = zlib.decompress(raw[HEADER.size:], wbits=-15)
                decoded[(record["x"], record["y"])] = np.frombuffer(
                    payload, dtype="<f4"
                ).reshape(17, 17)

            for y in (0, 3):
                for x in range(4):
                    next_x = (x + 1) % 4
                    np.testing.assert_allclose(
                        decoded[(x, y)][:, -1],
                        decoded[(next_x, y)][:, 0],
                        rtol=0.0,
                        atol=1e-6,
                    )

            self.assertEqual(metrics["sharedEdges"], 8)
            self.assertEqual(metrics["eastWestEdges"], 6)
            self.assertEqual(metrics["antimeridianEdges"], 2)
            self.assertEqual(metrics["northSouthEdges"], 0)
            self.assertEqual(metrics["maximumPostMismatchMetres"], 0.0)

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
            self.assertEqual(
                validate(
                    manifest_path,
                    verify_files=True,
                    require_seam_metrics=True,
                    max_seam_mismatch_metres=0.05,
                    verify_seams=True,
                ),
                [],
            )

            metrics = manifest["sharedEdgeMetrics"]
            self.assertEqual(
                metrics["sharedEdges"],
                metrics["eastWestEdges"] +
                metrics["northSouthEdges"] +
                metrics["antimeridianEdges"],
            )
            self.assertGreater(metrics["antimeridianEdges"], 0)

            # The validator must reject an over-threshold seam and missing metrics.
            manifest["sharedEdgeMetrics"]["maximumPostMismatchMetres"] = 0.051
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            seam_errors = validate(
                manifest_path, require_seam_metrics=True, max_seam_mismatch_metres=0.05
            )
            self.assertTrue(any("post-harmonization seam mismatch" in error for error in seam_errors))

            del manifest["sharedEdgeMetrics"]
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            missing_metric_errors = validate(manifest_path, require_seam_metrics=True)
            self.assertTrue(any("sharedEdgeMetrics is required" in error for error in missing_metric_errors))

            metrics["maximumPostMismatchMetres"] = 0.0
            manifest["sharedEdgeMetrics"] = metrics
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

            # Tamper one persisted shared edge, then update all file metadata.
            # The independent seam verifier must still reject the actual mismatch.
            records_by_key = {
                (record["z"], record["x"], record["y"]): record
                for record in manifest["tiles"]
            }
            damaged_record = next(
                record for record in manifest["tiles"]
                if record["z"] == 1
                and record["x"] == 1
                and (1, 0, record["y"]) in records_by_key
            )
            damaged_path = output_path / damaged_record["path"]
            damaged_raw = damaged_path.read_bytes()
            damaged_values = np.frombuffer(
                zlib.decompress(damaged_raw[HEADER.size:], wbits=-15),
                dtype="<f4",
            ).reshape(17, 17).copy()
            damaged_values[:, 0] += 1.0
            minimum, maximum = write_rght_tile(damaged_path, damaged_values, overwrite=True)
            updated_raw = damaged_path.read_bytes()
            damaged_record["minimumElevation"] = minimum
            damaged_record["maximumElevation"] = maximum
            damaged_record["sizeBytes"] = len(updated_raw)
            damaged_record["crc32"] = HEADER.unpack(updated_raw[:HEADER.size])[-1]
            damaged_record["checksum"] = hashlib.sha256(updated_raw).hexdigest()
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            persisted_seam_errors = validate(
                manifest_path,
                verify_files=True,
                require_seam_metrics=True,
                max_seam_mismatch_metres=0.05,
                verify_seams=True,
            )
            self.assertTrue(
                any("persisted post-harmonization edge mismatch exceeds" in error
                    for error in persisted_seam_errors),
                msg="persisted seam validation did not detect the edited edge: "
                    + repr(persisted_seam_errors),
            )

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
            north = decoded_tiles[(1, 0, 0)]
            south = decoded_tiles[(1, 0, 1)]
            np.testing.assert_allclose(
                north[-1, :], south[0, :], rtol=0.0, atol=1e-3, equal_nan=True
            )


if __name__ == "__main__":
    unittest.main()
