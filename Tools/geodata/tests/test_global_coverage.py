from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from validate_manifest import validate


def manifest_for_tiles(tiles: list[dict], zooms: list[int]) -> dict:
    return {
        "schemaVersion": 1,
        "datasetId": "coverage-test",
        "coordinateReferenceSystem": "EPSG:3857",
        "tileScheme": "XYZ",
        "tileFormat": "RGHT",
        "tileFormatVersion": 1,
        "payloadCompression": "deflate",
        "elevationUnit": "metre",
        "verticalDatum": "EGM2008",
        "sampleEncoding": "float32",
        "tileResolution": 257,
        "availableZooms": zooms,
        "tiles": tiles,
    }


def tile(z: int, x: int, y: int) -> dict:
    return {
        "z": z, "x": x, "y": y,
        "path": f"tiles/{z}/{x}/{y}.rght",
        "formatVersion": 1,
        "sizeBytes": 1024,
        "crc32": 0,
        "checksum": "0" * 64,
        "minimumElevation": -100.0,
        "maximumElevation": 100.0,
    }


class GlobalCoverageTests(unittest.TestCase):
    def write_manifest(self, root: Path, payload: dict) -> Path:
        path = root / "world-terrain.json"
        path.write_text(json.dumps(payload), encoding="utf-8")
        return path

    def test_complete_zoom_zero_is_globally_complete(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = self.write_manifest(Path(temporary), manifest_for_tiles([tile(0, 0, 0)], [0]))
            self.assertEqual(validate(path, require_global_coverage=True), [])

    def test_missing_tile_fails_global_coverage(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            tiles = [tile(1, x, y) for x, y in ((0, 0), (1, 0), (0, 1))]
            path = self.write_manifest(Path(temporary), manifest_for_tiles(tiles, [1]))
            errors = validate(path, require_global_coverage=True)
            self.assertTrue(any("zoom 1 is not globally complete" in e for e in errors))

    def test_complete_multiple_zoom_levels_pass(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            tiles = [tile(0, 0, 0)]
            tiles.extend(tile(1, x, y) for x in range(2) for y in range(2))
            path = self.write_manifest(Path(temporary), manifest_for_tiles(tiles, [0, 1]))
            self.assertEqual(validate(path, require_global_coverage=True), [])

    def test_empty_zoom_list_fails_global_coverage(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = self.write_manifest(Path(temporary), manifest_for_tiles([], []))
            errors = validate(path, require_global_coverage=True)
            self.assertTrue(any("requires at least one valid available zoom" in e for e in errors))


    def test_duplicate_tile_is_rejected_even_when_count_looks_complete(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            tiles = [tile(1, 0, 0), tile(1, 0, 0), tile(1, 1, 0), tile(1, 0, 1), tile(1, 1, 1)]
            path = self.write_manifest(Path(temporary), manifest_for_tiles(tiles, [1]))
            errors = validate(path, require_global_coverage=True)
            self.assertTrue(any("duplicates tile" in error for error in errors))

    def test_out_of_range_xyz_index_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            tiles = [tile(1, x, y) for x, y in ((0, 0), (1, 0), (0, 1), (2, 1))]
            path = self.write_manifest(Path(temporary), manifest_for_tiles(tiles, [1]))
            errors = validate(path, require_global_coverage=True)
            self.assertTrue(any("invalid XYZ indices" in error for error in errors))

    def test_default_validation_remains_compatible_with_bootstrap_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = self.write_manifest(Path(temporary), manifest_for_tiles([], []))
            self.assertEqual(validate(path), [])


if __name__ == "__main__":
    unittest.main()
