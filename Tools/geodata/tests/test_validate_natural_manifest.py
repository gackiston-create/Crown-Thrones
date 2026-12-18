#!/usr/bin/env python3
"""Tests for natural land-cover manifest validation."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import rasterio

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "Tools" / "geodata"))

from generate_natural_tiles import build_tiles  # noqa: E402
from validate_natural_manifest import validate  # noqa: E402


class NaturalManifestValidationTests(unittest.TestCase):
    def _build_dataset(self, root: Path) -> Path:
        source = root / "worldcover.tif"
        output = root / "output"
        source_manifest = root / "worldcover-source-manifest.json"
        with rasterio.open(
            source,
            "w",
            driver="GTiff",
            width=4,
            height=4,
            count=1,
            dtype="uint8",
            crs="EPSG:4326",
            transform=rasterio.transform.from_origin(-180, 85, 90, 42.5),
            nodata=0,
        ) as dataset:
            dataset.write(
                np.array(
                    [[60, 40, 50, 10], [100, 30, 80, 90],
                     [20, 70, 95, 10], [60, 60, 60, 60]],
                    dtype=np.uint8,
                ),
                1,
            )

        source_manifest.write_text(
            json.dumps({"tiles": [{"path": source.name}]}),
            encoding="utf-8",
        )

        from types import SimpleNamespace
        args = SimpleNamespace(
            worldcover=[str(source_manifest)],
            naturalness=[],
            bare_ground_mask=[],
            forest_management=[],
            hydrography=[],
            wetlands=[],
            snow_mask=[],
            glwd=[],
            human_modification=[],
            climate=[],
            rivers=[],
            river_min_zoom=4,
            output=str(output),
            dataset_id="test-natural",
            zoom_min=0,
            zoom_max=0,
            resolution=17,
            max_tiles=4,
        )
        return build_tiles(args)

    def test_generated_manifest_and_png_files_validate(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            manifest = self._build_dataset(Path(temporary))
            self.assertEqual(validate(manifest, verify_files=True), [])

    def test_unsafe_policy_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            manifest_path = self._build_dataset(Path(temporary))
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["policy"]["cropland"] = "keep"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            errors = validate(manifest_path)
            self.assertTrue(any("policy" in error for error in errors))

    def test_source_manifest_checksum_mismatch_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            manifest_path = self._build_dataset(Path(temporary))
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["sourceManifests"]["worldcover"][0]["sha256"] = "0" * 64
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            errors = validate(manifest_path)
            self.assertTrue(any("source manifest SHA-256 mismatch" in error for error in errors))

    def test_checksum_mismatch_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            manifest_path = self._build_dataset(Path(temporary))
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["tiles"][0]["checksum"] = "0" * 64
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            errors = validate(manifest_path, verify_files=True)
            self.assertTrue(any("SHA-256" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
