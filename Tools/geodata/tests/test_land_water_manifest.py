from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from validate_land_water_manifest import validate


def write_dataset(root: Path, zoom: int = 0, missing_last: bool = False) -> Path:
    source = {
        "datasetId": "gshhg-2.3.7-full-land-water-polygons",
        "humanMadeLayersImported": False,
        "license": "GNU Lesser General Public License (LGPL)",
        "archiveSha256": "a" * 64,
        "licenseFilesRetainedInDerivedArtifact": ["licenses/COPYING.LESSER"],
        "levels": {"5": "Antarctica ice-front (selected)", "6": "grounding line (alternative; not selected)"},
    }
    license_path = root / "licenses/COPYING.LESSER"
    license_path.parent.mkdir(parents=True, exist_ok=True)
    license_path.write_text("Test license text", encoding="utf-8")
    (root / "gshhg-source-manifest.json").write_text(
        json.dumps(source), encoding="utf-8"
    )
    from PIL import Image
    records = []
    count = 1 << zoom
    for y in range(count):
        for x in range(count):
            if missing_last and x == count - 1 and y == count - 1:
                continue
            relative = f"tiles/{zoom}/{x}/{y}.png"
            path = root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            image = Image.new("L", (17, 17), 255 if (x + y) % 2 == 0 else 0)
            image.save(path, format="PNG")
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            records.append({
                "z": zoom, "x": x, "y": y, "path": relative,
                "sha256": digest, "landPixels": 289 if (x + y) % 2 == 0 else 0,
                "waterPixels": 0 if (x + y) % 2 == 0 else 289,
            })
    manifest = {
        "schemaVersion": 1,
        "datasetId": "regnaris-gshhg-land-water-v1",
        "coordinateReferenceSystem": "EPSG:3857",
        "tileScheme": "XYZ",
        "tileFormat": "PNG-L",
        "sampleMeaning": {"0": "water", "255": "land"},
        "sampleEncoding": "UNorm8-0-water-255-land",
        "tileResolution": 17,
        "availableZooms": [zoom],
        "polygonSource": "GSHHG 2.3.7 full resolution",
        "polygonLevels": ["L1", "L2", "L3", "L4", "L5"],
        "sourceManifest": "gshhg-source-manifest.json",
        "geometryValidation": "geometry-validation.json",
        "tiles": records,
    }
    (root / "geometry-validation.json").write_text(json.dumps([{"level": i, "inputFeatures": 1, "validatedFeatures": 1, "invalidBeforeRepair": 0, "invalidAfterRepair": 0, "emptyOrNonPolygonFeaturesRemoved": 0} for i in range(1, 6)]), encoding="utf-8")
    path = root / "land-water.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    return path


class LandWaterManifestTests(unittest.TestCase):
    def test_complete_zoom_zero_manifest_passes_file_validation(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = write_dataset(Path(temporary))
            self.assertEqual(validate(path, verify_files=True, require_global_coverage=True), [])

    def test_missing_xyz_tile_fails_global_coverage(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = write_dataset(Path(temporary), zoom=1, missing_last=True)
            errors = validate(path, require_global_coverage=True)
            self.assertTrue(any("not globally complete" in error for error in errors))

    def test_invalid_png_sample_value_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = write_dataset(Path(temporary))
            tile_path = Path(temporary) / "tiles/0/0/0.png"
            from PIL import Image
            Image.new("L", (17, 17), 2).save(tile_path, format="PNG")
            manifest = json.loads(path.read_text(encoding="utf-8"))
            manifest["tiles"][0]["sha256"] = hashlib.sha256(tile_path.read_bytes()).hexdigest()
            path.write_text(json.dumps(manifest), encoding="utf-8")
            errors = validate(path, verify_files=True)
            self.assertTrue(any("values outside 0/255" in error for error in errors))

    def test_missing_retained_license_text_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = write_dataset(Path(temporary))
            (Path(temporary) / "licenses/COPYING.LESSER").unlink()
            errors = validate(path)
            self.assertTrue(any("retained license file is missing" in error for error in errors))

    def test_sample_meaning_requires_full_intensity_land(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = write_dataset(Path(temporary))
            manifest = json.loads(path.read_text(encoding="utf-8"))
            manifest["sampleMeaning"] = {"0": "water", "1": "land"}
            path.write_text(json.dumps(manifest), encoding="utf-8")
            errors = validate(path)
            self.assertTrue(any("0 to water and 255 to land" in error for error in errors))

    def test_unknown_sample_encoding_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = write_dataset(Path(temporary))
            manifest = json.loads(path.read_text(encoding="utf-8"))
            manifest["sampleEncoding"] = "legacy-0-water-1-land"
            path.write_text(json.dumps(manifest), encoding="utf-8")
            errors = validate(path)
            self.assertTrue(any("sampleEncoding must be" in error for error in errors))

    def test_human_made_or_wrong_source_provenance_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = write_dataset(Path(temporary))
            source_path = Path(temporary) / "gshhg-source-manifest.json"
            source = json.loads(source_path.read_text(encoding="utf-8"))
            source["humanMadeLayersImported"] = True
            source_path.write_text(json.dumps(source), encoding="utf-8")
            errors = validate(path)
            self.assertTrue(any("natural-only layers" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
