#!/usr/bin/env python3
"""Tests for natural-only RGBA land-cover tile generation."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import rasterio
from rasterio.transform import from_bounds, from_origin

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "Tools" / "geodata"))

from generate_natural_tiles import (  # noqa: E402
    build_mosaic_vrt,
    build_tiles,
    rasterize_river_sources,
    resolve_rasters,
    rgba_from_classes,
    subset_mosaic_vrt,
    write_png,
)
from regnaris_geodata.natural_landcover import (  # noqa: E402
    BARE_GROUND,
    FOREST,
    NODATA,
)


class NaturalTileGenerationTests(unittest.TestCase):
    def test_glwd_classes_keep_natural_water_and_wetlands_only(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "worldcover.tif"
            glwd = root / "glwd-main-class.tif"
            output = root / "output"
            transform = from_bounds(-180, -85, 180, 85, 4, 4)
            with rasterio.open(
                source, "w", driver="GTiff", width=4, height=4,
                count=1, dtype="uint8", crs="EPSG:4326", transform=transform,
                nodata=0,
            ) as dataset:
                dataset.write(np.zeros((4, 4), dtype=np.uint8), 1)
            glwd_classes = np.array(
                [[1, 3, 7, 28], [29, 33, 6, 2], [4, 5, 8, 27], [10, 11, 12, 13]],
                dtype=np.uint8,
            )
            glwd_transform = from_bounds(-180, -85, 180, 85, 4, 4)
            with rasterio.open(
                glwd, "w", driver="GTiff", width=4, height=4,
                count=1, dtype="uint8", crs="EPSG:4326", transform=glwd_transform,
                nodata=0,
            ) as dataset:
                dataset.write(glwd_classes, 1)

            from types import SimpleNamespace
            args = SimpleNamespace(
                worldcover=[str(source)],
                naturalness=[],
                bare_ground_mask=[],
                forest_management=[],
                hydrography=[],
                wetlands=[],
                snow_mask=[],
                glwd=[str(glwd)],
                human_modification=[],
                climate=[],
                rivers=[],
                river_min_zoom=0,
                output=str(output),
                zoom_min=0,
                zoom_max=0,
                resolution=17,
                max_tiles=1,
                dataset_id="test-glwd-natural",
            )
            manifest_path = build_tiles(args)
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            counts = manifest["tiles"][0]["classCounts"]
            self.assertIn("6", counts)
            self.assertIn("7", counts)
            self.assertIn("8", counts)
            self.assertNotIn("3", counts)
            self.assertNotIn("10", counts)
            self.assertNotIn("33", counts)

    def test_source_extent_union_keeps_glwd_polar_tiles_outside_worldcover(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            worldcover = root / "worldcover.tif"
            glwd = root / "glwd-polar.tif"
            output = root / "output"

            worldcover_transform = from_bounds(-180, -60, 180, 84, 4, 4)
            with rasterio.open(
                worldcover, "w", driver="GTiff", width=4, height=4,
                count=1, dtype="uint8", crs="EPSG:4326",
                transform=worldcover_transform, nodata=0,
            ) as dataset:
                dataset.write(np.full((4, 4), 100, dtype=np.uint8), 1)

            glwd_transform = from_bounds(-180, -85, 180, -60, 4, 4)
            with rasterio.open(
                glwd, "w", driver="GTiff", width=4, height=4,
                count=1, dtype="uint8", crs="EPSG:4326",
                transform=glwd_transform, nodata=0,
            ) as dataset:
                dataset.write(np.ones((4, 4), dtype=np.uint8), 1)

            from types import SimpleNamespace
            args = SimpleNamespace(
                worldcover=[str(worldcover)],
                naturalness=[],
                bare_ground_mask=[],
                forest_management=[],
                hydrography=[],
                wetlands=[],
                snow_mask=[],
                glwd=[str(glwd)],
                human_modification=[],
                climate=[],
                rivers=[],
                river_min_zoom=0,
                output=str(output),
                dataset_id="test-polar-source-union",
                zoom_min=2,
                zoom_max=2,
                resolution=17,
                max_tiles=16,
            )
            manifest_path = build_tiles(args)
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            polar_tiles = [
                tile for tile in manifest["tiles"]
                if tile["y"] == 3 and "6" in tile["classCounts"]
            ]
            self.assertTrue(polar_tiles)

    def test_glwd_can_generate_natural_water_without_worldcover(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            glwd = root / "glwd-main-class.tif"
            output = root / "output"
            transform = from_bounds(-180, -85, 180, 85, 4, 4)
            classes = np.array(
                [[1, 3, 7, 28], [29, 33, 6, 2], [4, 5, 8, 27], [10, 11, 12, 13]],
                dtype=np.uint8,
            )
            with rasterio.open(
                glwd, "w", driver="GTiff", width=4, height=4,
                count=1, dtype="uint8", crs="EPSG:4326",
                transform=transform, nodata=0,
            ) as dataset:
                dataset.write(classes, 1)

            from types import SimpleNamespace
            args = SimpleNamespace(
                worldcover=[],
                naturalness=[],
                bare_ground_mask=[],
                forest_management=[],
                hydrography=[],
                wetlands=[],
                snow_mask=[],
                glwd=[str(glwd)],
                human_modification=[],
                climate=[],
                rivers=[],
                river_min_zoom=0,
                output=str(output),
                zoom_min=0,
                zoom_max=0,
                resolution=17,
                max_tiles=1,
                dataset_id="test-glwd-only",
            )
            manifest_path = build_tiles(args)
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            counts = manifest["tiles"][0]["classCounts"]
            self.assertIn("6", counts)
            self.assertIn("7", counts)
            self.assertIn("8", counts)
            self.assertNotIn("3", counts)
            self.assertNotIn("33", counts)

    def test_forest_tile_uses_ghm_zero_screen(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            worldcover = root / "worldcover.tif"
            forest_management = root / "forest-management.tif"
            human_modification = root / "ghm.tif"
            glwd = root / "glwd.tif"
            transform = from_bounds(-180, -85, 180, 85, 4, 4)

            with rasterio.open(
                worldcover, "w", driver="GTiff", width=4, height=4,
                count=1, dtype="uint8", crs="EPSG:4326",
                transform=transform, nodata=0,
            ) as dataset:
                dataset.write(np.full((4, 4), 10, dtype=np.uint8), 1)
            with rasterio.open(
                forest_management, "w", driver="GTiff", width=4, height=4,
                count=1, dtype="uint8", crs="EPSG:4326",
                transform=transform, nodata=0,
            ) as dataset:
                dataset.write(np.full((4, 4), 11, dtype=np.uint8), 1)
            water_classes = np.zeros((4, 4), dtype=np.uint8)
            water_classes[0, 0] = 1
            with rasterio.open(
                glwd, "w", driver="GTiff", width=4, height=4,
                count=1, dtype="uint8", crs="EPSG:4326",
                transform=transform, nodata=0,
            ) as dataset:
                dataset.write(water_classes, 1)
            with rasterio.open(
                human_modification, "w", driver="GTiff", width=4, height=4,
                count=1, dtype="float32", crs="EPSG:4326",
                transform=transform, nodata=-9999.0,
            ) as dataset:
                dataset.write(np.zeros((4, 4), dtype=np.float32), 1)

            from types import SimpleNamespace
            def build(output: Path) -> dict:
                args = SimpleNamespace(
                    worldcover=[str(worldcover)],
                    naturalness=[],
                    bare_ground_mask=[],
                    forest_management=[str(forest_management)],
                    hydrography=[],
                    wetlands=[],
                    snow_mask=[],
                    glwd=[str(glwd)],
                    human_modification=[str(human_modification)],
                    climate=[],
                    rivers=[],
                    river_min_zoom=0,
                    output=str(output),
                    dataset_id="test-forest-ghm",
                    zoom_min=0,
                    zoom_max=0,
                    resolution=17,
                    max_tiles=1,
                )
                manifest_path = build_tiles(args)
                return json.loads(manifest_path.read_text(encoding="utf-8"))

            accepted = build(root / "accepted")
            self.assertIn("1", accepted["tiles"][0]["classCounts"])

            with rasterio.open(human_modification, "r+") as dataset:
                dataset.write(np.full((4, 4), 0.1, dtype=np.float32), 1)

            rejected = build(root / "rejected")
            self.assertNotIn("1", rejected["tiles"][0]["classCounts"])
            self.assertIn("6", rejected["tiles"][0]["classCounts"])

    def test_koppen_polar_climate_turns_observed_lichen_into_tundra(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            worldcover = root / "worldcover.tif"
            climate = root / "koppen.tif"
            output = root / "output"
            transform = from_bounds(-180, -85, 180, 85, 4, 4)
            landcover = np.full((4, 4), 100, dtype=np.uint8)
            climate_classes = np.array(
                [[30, 31, 29, 1], [30, 31, 29, 1], [30, 31, 29, 1], [30, 31, 29, 1]],
                dtype=np.uint8,
            )
            for path, values in ((worldcover, landcover), (climate, climate_classes)):
                with rasterio.open(
                    path, "w", driver="GTiff", width=4, height=4,
                    count=1, dtype="uint8", crs="EPSG:4326",
                    transform=transform, nodata=0,
                ) as dataset:
                    dataset.write(values, 1)

            from types import SimpleNamespace
            args = SimpleNamespace(
                worldcover=[str(worldcover)],
                naturalness=[],
                bare_ground_mask=[],
                forest_management=[],
                hydrography=[],
                wetlands=[],
                snow_mask=[],
                glwd=[],
                human_modification=[],
                climate=[str(climate)],
                rivers=[],
                river_min_zoom=0,
                output=str(output),
                zoom_min=0,
                zoom_max=0,
                resolution=17,
                max_tiles=1,
                dataset_id="test-koppen-tundra",
            )
            manifest_path = build_tiles(args)
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            counts = manifest["tiles"][0]["classCounts"]
            self.assertIn("10", counts)
            self.assertIn("9", counts)
            self.assertEqual(
                manifest["policy"]["tundra"],
                "WorldCover moss/lichen class 100 is mapped to tundra only with Köppen-Geiger polar classes ET (30) or EF (31)",
            )

    def test_remote_worldcover_manifest_resolves_to_vsi_curl_sources(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            manifest = Path(temporary) / "worldcover-source-manifest.json"
            manifest.write_text(
                json.dumps({
                    "datasetId": "esa-worldcover-2021-v200",
                    "tiles": [{
                        "path": "N51E015_Map.tif",
                        "url": "https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/N51E015_Map.tif",
                    }],
                }),
                encoding="utf-8",
            )
            sources = resolve_rasters([str(manifest)], "WorldCover")
            self.assertEqual(len(sources), 1)
            self.assertTrue(sources[0].startswith("/vsicurl/https://"))
            self.assertTrue(sources[0].endswith("N51E015_Map.tif"))

    def test_rgba_palette_keeps_nodata_transparent(self) -> None:
        classes = np.array([[NODATA, FOREST, BARE_GROUND]], dtype=np.uint8)
        rgba = rgba_from_classes(classes)
        self.assertEqual(tuple(rgba[0, 0]), (0, 0, 0, 0))
        self.assertEqual(tuple(rgba[0, 1]), (43, 91, 48, 255))
        self.assertEqual(tuple(rgba[0, 2]), (157, 139, 111, 255))

    def test_png_is_written_as_four_band_rgba(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "tile.png"
            rgba = rgba_from_classes(np.array([[FOREST, NODATA]], dtype=np.uint8))
            write_png(path, rgba)
            with rasterio.open(path) as dataset:
                self.assertEqual(dataset.count, 4)
                self.assertEqual(dataset.dtypes, ("uint8",) * 4)
                decoded = np.stack(
                    [dataset.read(index) for index in range(1, 5)], axis=-1
                )
            np.testing.assert_array_equal(decoded, rgba)

    def test_generator_applies_only_explicit_natural_masks(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "worldcover.tif"
            natural_mask = root / "naturalness.tif"
            forest_management = root / "forest-management.tif"
            output = root / "output"
            transform = from_origin(-180, 85, 90, 42.5)
            data = np.array(
                [[10, 20, 30, 95], [70, 80, 90, 40],
                 [50, 60, 100, 10], [20, 30, 40, 50]],
                dtype=np.uint8,
            )
            forest_classes = np.where(data == 10, 11, 0).astype(np.uint8)
            for path, values in (
                (source, data),
                (natural_mask, np.ones((4, 4), dtype=np.uint8)),
                (forest_management, forest_classes),
            ):
                with rasterio.open(
                    path,
                    "w",
                    driver="GTiff",
                    width=4,
                    height=4,
                    count=1,
                    dtype="uint8",
                    crs="EPSG:4326",
                    transform=transform,
                    nodata=0,
                ) as dataset:
                    dataset.write(values, 1)

            from types import SimpleNamespace
            args = SimpleNamespace(
                worldcover=[str(source)],
                naturalness=[str(natural_mask)],
                bare_ground_mask=[],
                forest_management=[str(forest_management)],
                hydrography=[],
                wetlands=[],
                snow_mask=[],
                glwd=[],
                human_modification=[],
                climate=[],
                rivers=[],
                river_min_zoom=4,
                output=str(output),
                dataset_id="test-natural-mask",
                zoom_min=0,
                zoom_max=0,
                resolution=17,
                max_tiles=4,
            )
            manifest_path = build_tiles(args)
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            counts = {}
            for record in manifest["tiles"]:
                for class_id, count in record["classCounts"].items():
                    counts[class_id] = counts.get(class_id, 0) + count

            self.assertIn("1", counts)
            self.assertIn("2", counts)
            self.assertIn("3", counts)
            self.assertIn("8", counts)
            self.assertIn("5", counts)
            self.assertNotIn("6", counts)
            self.assertNotIn("7", counts)

    def test_hydrorivers_lines_rasterize_to_natural_water_mask(self) -> None:
        import fiona
        from rasterio.transform import from_bounds, from_origin

        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "rivers.geojson"
            schema = {
                "geometry": "LineString",
                "properties": {"reach_id": "int", "ORD_STRA": "int"},
            }
            with fiona.open(
                path,
                "w",
                driver="GeoJSON",
                crs="EPSG:4326",
                schema=schema,
            ) as collection:
                collection.write({
                    "geometry": {
                        "type": "LineString",
                        "coordinates": [(-10.0, 0.0), (10.0, 0.0)],
                    },
                    "properties": {"reach_id": 1, "ORD_STRA": 6},
                })

            transform = from_origin(-1500000, 1500000, 187500, 187500)
            mask = rasterize_river_sources(
                [path],
                (-1500000, -1500000, 1500000, 1500000),
                transform,
                (16, 16),
            )
            self.assertGreater(int(np.count_nonzero(mask)), 0)
            self.assertEqual(int(mask.max()), 1)

    def test_vrt_mosaics_adjacent_source_tiles_without_loading_all(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            paths = [root / "west.tif", root / "east.tif"]
            for path, left, value in ((paths[0], 0, 10), (paths[1], 2, 20)):
                with rasterio.open(
                    path,
                    "w",
                    driver="GTiff",
                    width=2,
                    height=2,
                    count=1,
                    dtype="uint8",
                    crs="EPSG:4326",
                    transform=from_origin(left, 2, 1, 1),
                    nodata=0,
                ) as dataset:
                    dataset.write(
                        np.full((2, 2), value, dtype=np.uint8),
                        1,
                    )

            vrt_path = build_mosaic_vrt(paths, root / "worldcover.vrt")
            with rasterio.open(vrt_path) as mosaic:
                self.assertEqual((mosaic.width, mosaic.height), (4, 2))
                values = mosaic.read(1)
            np.testing.assert_array_equal(
                values,
                np.array([[10, 10, 20, 20], [10, 10, 20, 20]], dtype=np.uint8),
            )

    def test_worldcover_subset_vrt_contains_only_intersecting_cogs(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            paths = [root / "west.tif", root / "east.tif"]
            for path, left, value in ((paths[0], 0, 10), (paths[1], 2, 20)):
                with rasterio.open(
                    path,
                    "w",
                    driver="GTiff",
                    width=2,
                    height=2,
                    count=1,
                    dtype="uint8",
                    crs="EPSG:4326",
                    transform=from_origin(left, 2, 1, 1),
                    nodata=0,
                ) as dataset:
                    dataset.write(np.full((2, 2), value, dtype=np.uint8), 1)

            source_vrt = build_mosaic_vrt(paths, root / "worldcover.vrt")
            subset_vrt, source_count = subset_mosaic_vrt(
                source_vrt,
                root / "subsets" / "west.vrt",
                (0.0, 0.0, 2.0, 2.0),
            )

            self.assertIsNotNone(subset_vrt)
            self.assertEqual(source_count, 1)
            with rasterio.open(subset_vrt) as subset:
                np.testing.assert_array_equal(
                    subset.read(1),
                    np.array([[10, 10, 0, 0], [10, 10, 0, 0]], dtype=np.uint8),
                )

            missing_vrt, missing_count = subset_mosaic_vrt(
                source_vrt,
                root / "subsets" / "missing.vrt",
                (20.0, 20.0, 22.0, 22.0),
            )
            self.assertIsNone(missing_vrt)
            self.assertEqual(missing_count, 0)

    def test_generator_requires_glwd_and_builds_natural_river_overlay(self) -> None:
        import fiona
        from types import SimpleNamespace

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            river_path = root / "rivers.geojson"
            glwd_path = root / "glwd.tif"
            output = root / "river-output"
            schema = {
                "geometry": "LineString",
                "properties": {"reach_id": "int", "ORD_STRA": "int"},
            }
            with fiona.open(
                river_path,
                "w",
                driver="GeoJSON",
                crs="EPSG:4326",
                schema=schema,
            ) as collection:
                collection.write({
                    "geometry": {
                        "type": "LineString",
                        "coordinates": [(-10.0, 0.0), (10.0, 0.0)],
                    },
                    "properties": {"reach_id": 1, "ORD_STRA": 6},
                })

            glwd_transform = from_bounds(-180, -85, 180, 85, 4, 4)
            with rasterio.open(
                glwd_path,
                "w",
                driver="GTiff",
                width=4,
                height=4,
                count=1,
                dtype="uint8",
                crs="EPSG:4326",
                transform=glwd_transform,
                nodata=0,
            ) as dataset:
                dataset.write(np.zeros((4, 4), dtype=np.uint8), 1)

            args = SimpleNamespace(
                worldcover=[],
                naturalness=[],
                bare_ground_mask=[],
                forest_management=[],
                hydrography=[],
                wetlands=[],
                snow_mask=[],
                glwd=[],
                human_modification=[],
                climate=[],
                rivers=[str(river_path)],
                river_min_zoom=0,
                output=str(output),
                dataset_id="test-rivers-only",
                zoom_min=0,
                zoom_max=0,
                resolution=17,
                max_tiles=4,
            )
            with self.assertRaisesRegex(ValueError, "requires a GLWD v2 mask"):
                build_tiles(args)

            args.glwd = [str(glwd_path)]
            manifest_path = build_tiles(args)
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            self.assertIn("Global Lakes and Wetlands Database", manifest["sourceDataset"])
            self.assertIn("HydroRIVERS", manifest["sourceDataset"])
            self.assertTrue(manifest["tiles"])
            self.assertTrue(
                all("6" in record["classCounts"] for record in manifest["tiles"])
            )

    def test_generator_creates_aligned_xyz_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "worldcover.tif"
            output = root / "output"
            source_manifest = root / "worldcover-source-manifest.json"
            data = np.array(
                [[60, 40, 50, 10], [100, 30, 80, 90],
                 [20, 70, 95, 10], [60, 60, 60, 60]],
                dtype=np.uint8,
            )
            with rasterio.open(
                source,
                "w",
                driver="GTiff",
                width=4,
                height=4,
                count=1,
                dtype="uint8",
                crs="EPSG:4326",
                transform=from_origin(-180, 85, 90, 42.5),
                nodata=0,
            ) as dataset:
                dataset.write(data, 1)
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
            manifest_path = build_tiles(args)
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            self.assertEqual(manifest["tileScheme"], "XYZ")
            self.assertEqual(manifest["tileFormat"], "PNG RGBA")
            self.assertEqual(manifest["policy"]["cropland"], "excluded")
            self.assertEqual(manifest["policy"]["builtUp"], "excluded")
            source_record = manifest["sourceManifests"]["worldcover"][0]
            self.assertIs(source_record["provenanceOnly"], True)
            self.assertTrue((output / source_record["path"]).is_file())
            self.assertTrue(manifest["tiles"])
            for record in manifest["tiles"]:
                tile_path = output / record["path"]
                self.assertTrue(tile_path.is_file())
                self.assertEqual(len(record["checksum"]), 64)


if __name__ == "__main__":
    unittest.main()
