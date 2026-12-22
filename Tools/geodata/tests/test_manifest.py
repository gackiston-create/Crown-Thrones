import json
import sys
import tempfile
import unittest
from pathlib import Path

GEODATA_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(GEODATA_ROOT))

from validate_manifest import validate


class ManifestValidationTests(unittest.TestCase):
    def make_manifest(self):
        return {
            "schemaVersion": 1,
            "datasetId": "unit-test",
            "coordinateReferenceSystem": "EPSG:3857",
            "tileScheme": "XYZ",
            "tileFormat": "RGHT",
            "tileFormatVersion": 1,
            "payloadCompression": "deflate",
            "elevationUnit": "metre",
            "verticalDatum": "test datum",
            "sampleEncoding": "float32",
            "tileResolution": 257,
            "availableZooms": [],
            "tiles": [],
        }

    def make_tile(self, z=0, x=0, y=0, path="tiles/0/0/0.rght"):
        return {
            "z": z,
            "x": x,
            "y": y,
            "path": path,
            "formatVersion": 1,
            "sizeBytes": 1024,
            "crc32": 0,
            "checksum": "a" * 64,
            "minimumElevation": 0.0,
            "maximumElevation": 100.0,
        }

    def validate_object(self, payload):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "manifest.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            return validate(path)

    def test_empty_manifest_is_valid(self):
        self.assertEqual(self.validate_object(self.make_manifest()), [])

    def test_runtime_maximum_resolution_is_valid(self):
        for resolution in (513, 1025):
            with self.subTest(resolution=resolution):
                payload = self.make_manifest()
                payload["tileResolution"] = resolution
                self.assertEqual(self.validate_object(payload), [])

    def test_resolution_above_runtime_limit_is_rejected(self):
        payload = self.make_manifest()
        payload["tileResolution"] = 2049
        errors = self.validate_object(payload)
        self.assertTrue(any("from 17 to 1025" in error for error in errors))

    def test_boolean_resolution_is_rejected(self):
        payload = self.make_manifest()
        payload["tileResolution"] = True
        errors = self.validate_object(payload)
        self.assertTrue(any("tileResolution must be an integer" in error for error in errors))

    def test_non_power_of_two_plus_one_resolution_is_rejected(self):
        payload = self.make_manifest()
        payload["tileResolution"] = 258
        errors = self.validate_object(payload)
        self.assertTrue(any("2^n + 1" in error for error in errors))

    def test_duplicate_tile_is_rejected(self):
        payload = self.make_manifest()
        tile = self.make_tile()
        payload["tiles"] = [tile, dict(tile)]
        payload["availableZooms"] = [0]
        errors = self.validate_object(payload)
        self.assertTrue(any("duplicates tile" in error for error in errors))

    def test_path_traversal_is_rejected(self):
        payload = self.make_manifest()
        payload["availableZooms"] = [0]
        payload["tiles"] = [self.make_tile(path="../outside.rght")]
        errors = self.validate_object(payload)
        self.assertTrue(any("must not escape" in error for error in errors))

    def test_invalid_xyz_index_is_rejected(self):
        payload = self.make_manifest()
        payload["availableZooms"] = [1]
        payload["tiles"] = [self.make_tile(z=1, x=2, y=0, path="tiles/1/2/0.rght")]
        errors = self.validate_object(payload)
        self.assertTrue(any("invalid XYZ" in error for error in errors))

    def test_zoom_list_must_match_tiles(self):
        payload = self.make_manifest()
        payload["availableZooms"] = [2]
        errors = self.validate_object(payload)
        self.assertTrue(any("must match" in error for error in errors))

    def test_boolean_schema_version_is_rejected(self):
        payload = self.make_manifest()
        payload["schemaVersion"] = True
        errors = self.validate_object(payload)
        self.assertTrue(any("schemaVersion must be 1" in error for error in errors))

    def test_tile_path_must_match_xyz_identity(self):
        payload = self.make_manifest()
        payload["availableZooms"] = [1]
        payload["tiles"] = [self.make_tile(z=1, x=0, y=0, path="tiles/1/1/0.rght")]
        errors = self.validate_object(payload)
        self.assertTrue(any("match its XYZ identity" in error for error in errors))

    def test_windows_path_separator_is_rejected(self):
        payload = self.make_manifest()
        payload["availableZooms"] = [0]
        payload["tiles"] = [self.make_tile(path="tiles\\0\\0\\0.rght")]
        errors = self.validate_object(payload)
        self.assertTrue(any("forward slashes" in error for error in errors))

    def test_wrong_tile_format_is_rejected(self):
        payload = self.make_manifest()
        payload["tileFormat"] = "GEOTIFF"
        errors = self.validate_object(payload)
        self.assertTrue(any("tileFormat must be RGHT" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
