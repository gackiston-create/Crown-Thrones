#!/usr/bin/env python3
"""Tests for natural-only WorldCover class mapping."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "Tools" / "geodata"))

from regnaris_geodata.natural_landcover import (  # noqa: E402
    BARE_GROUND,
    FOREST,
    GRASSLAND,
    MANGROVE,
    MOSS_LICHEN,
    NATURAL_WATER,
    NODATA,
    SHRUBLAND,
    SNOW_ICE,
    TUNDRA,
    DESERT,
    WETLAND,
    map_worldcover_classes,
    map_glwd_classes,
    filter_river_mask_for_natural_water,
    map_tundra_mask,
    map_desert_mask,
)


class NaturalLandCoverTests(unittest.TestCase):
    def test_human_made_classes_are_always_excluded(self) -> None:
        source = np.array([[40, 50, 0, 255]], dtype=np.uint8)
        result = map_worldcover_classes(source)
        np.testing.assert_array_equal(result, np.zeros_like(source))

    def test_vegetation_requires_naturalness_mask(self) -> None:
        source = np.array([[10, 20, 30, 95]], dtype=np.uint8)
        blocked = map_worldcover_classes(source)
        np.testing.assert_array_equal(blocked, np.zeros_like(source))

        natural = np.ones(source.shape, dtype=bool)
        accepted = map_worldcover_classes(
            source,
            naturalness_mask=natural,
            forest_management_mask=natural,
        )
        np.testing.assert_array_equal(
            accepted,
            np.array([[FOREST, SHRUBLAND, GRASSLAND, MANGROVE]], dtype=np.uint8),
        )

        without_forest_evidence = map_worldcover_classes(
            source, naturalness_mask=natural
        )
        self.assertEqual(int(without_forest_evidence[0, 0]), int(NODATA))

        human_modified = np.array([[False, True, True, True]], dtype=bool)
        screened = map_worldcover_classes(
            source,
            naturalness_mask=human_modified,
            forest_management_mask=natural,
        )
        np.testing.assert_array_equal(
            screened,
            np.array([[NODATA, SHRUBLAND, GRASSLAND, MANGROVE]], dtype=np.uint8),
        )

    def test_worldcover_snow_is_observed_but_water_needs_hydrography(self) -> None:
        source = np.array([[70, 80, 90]], dtype=np.uint8)
        observed = map_worldcover_classes(source)
        np.testing.assert_array_equal(
            observed,
            np.array([[SNOW_ICE, NODATA, NODATA]], dtype=np.uint8),
        )

        climate = np.array([[False, False, False]], dtype=bool)
        hydro = np.array([[False, True, False]], dtype=bool)
        wetlands = np.array([[False, False, True]], dtype=bool)
        filtered = map_worldcover_classes(
            source,
            hydrography_mask=hydro,
            wetland_mask=wetlands,
            climate_snow_mask=climate,
        )
        np.testing.assert_array_equal(
            filtered,
            np.array([[NODATA, NATURAL_WATER, WETLAND]], dtype=np.uint8),
        )

    def test_bare_ground_requires_geology_mask(self) -> None:
        source = np.array([[60, 100]], dtype=np.uint8)
        blocked = map_worldcover_classes(source)
        np.testing.assert_array_equal(
            blocked,
            np.array([[NODATA, MOSS_LICHEN]], dtype=np.uint8),
        )
        geology = np.array([[True, False]], dtype=bool)
        accepted = map_worldcover_classes(source, bare_ground_mask=geology)
        np.testing.assert_array_equal(
            accepted,
            np.array([[BARE_GROUND, MOSS_LICHEN]], dtype=np.uint8),
        )

    def test_masks_must_match_source_shape_and_type(self) -> None:
        source = np.array([[10, 20]], dtype=np.uint8)
        with self.assertRaisesRegex(ValueError, "same shape"):
            map_worldcover_classes(
                source, naturalness_mask=np.ones((1, 1), dtype=bool)
            )
        with self.assertRaisesRegex(ValueError, "boolean"):
            map_worldcover_classes(
                source, naturalness_mask=np.ones(source.shape, dtype=np.uint8)
            )
        with self.assertRaisesRegex(ValueError, "bare_ground_mask"):
            map_worldcover_classes(
                source, bare_ground_mask=np.ones((1, 1), dtype=bool)
            )
        with self.assertRaisesRegex(ValueError, "forest_management_mask"):
            map_worldcover_classes(
                source, forest_management_mask=np.ones((1, 1), dtype=bool)
            )

    def test_glwd_excludes_reservoirs_unknown_water_and_rice_paddies(self) -> None:
        source = np.array(
            [[0, 1, 2, 3, 4, 5, 6, 7, 8, 27, 28, 29, 30, 31, 32, 33, 99]],
            dtype=np.uint8,
        )
        water, wetland, mangrove = map_glwd_classes(source)
        np.testing.assert_array_equal(
            np.flatnonzero(water),
            np.array([1, 2, 4, 5, 7]),
        )
        np.testing.assert_array_equal(
            np.flatnonzero(wetland),
            np.array([8, 9, 11, 12, 13]),
        )
        np.testing.assert_array_equal(
            np.flatnonzero(mangrove),
            np.array([10]),
        )

    def test_tundra_requires_observed_moss_lichen_and_polar_climate(self) -> None:
        landcover = np.array([[100, 100, 100, 30, 70]], dtype=np.uint8)
        climate = np.array([[30, 31, 29, 30, 31]], dtype=np.uint8)
        mask = map_tundra_mask(landcover, climate)
        np.testing.assert_array_equal(
            mask,
            np.array([[True, True, False, False, False]]),
        )
        self.assertEqual(int(TUNDRA), 10)

    def test_desert_requires_bare_ground_arid_climate_and_zero_human_modification(self) -> None:
        landcover = np.array([[60, 60, 60, 20, 60]], dtype=np.uint8)
        climate = np.array([[5, 6, 7, 6, 6]], dtype=np.uint8)
        natural = np.array([[True, True, True, True, False]])
        mask = map_desert_mask(landcover, climate, natural)
        np.testing.assert_array_equal(
            mask,
            np.array([[True, True, False, False, False]]),
        )
        self.assertEqual(int(DESERT), 11)

    def test_desert_stays_unclassified_without_independent_evidence(self) -> None:
        landcover = np.array([[60, 60]], dtype=np.uint8)
        natural = np.array([[True, True]])
        np.testing.assert_array_equal(
            map_desert_mask(landcover, None, natural),
            np.array([[False, False]]),
        )
        with self.assertRaisesRegex(ValueError, "boolean array"):
            map_desert_mask(
                landcover,
                np.array([[5, 6]], dtype=np.uint8),
                np.array([[1, 0]], dtype=np.uint8),
            )

    def test_tundra_stays_unclassified_without_climate_evidence(self) -> None:
        landcover = np.array([[100, 100]], dtype=np.uint8)
        np.testing.assert_array_equal(
            map_tundra_mask(landcover, None),
            np.array([[False, False]]),
        )

    def test_tundra_climate_mask_requires_matching_integer_dimensions(self) -> None:
        landcover = np.array([[100, 100]], dtype=np.uint8)
        with self.assertRaisesRegex(ValueError, "matching dimensions"):
            map_tundra_mask(landcover, np.array([[30]], dtype=np.uint8))
        with self.assertRaisesRegex(ValueError, "integer array"):
            map_tundra_mask(landcover, np.array([[30.0, 31.0]], dtype=np.float32))

    def test_river_lines_are_removed_from_excluded_glwd_water_classes(self) -> None:
        river = np.ones((1, 7), dtype=bool)
        glwd = np.array([[0, 1, 3, 6, 32, 33, 4]], dtype=np.uint8)
        filtered = filter_river_mask_for_natural_water(river, glwd)
        np.testing.assert_array_equal(
            filtered,
            np.array([[True, True, False, False, False, False, True]]),
        )

    def test_river_mask_is_unchanged_without_glwd_source(self) -> None:
        river = np.array([[True, False, True]], dtype=bool)
        np.testing.assert_array_equal(
            filter_river_mask_for_natural_water(river, None),
            river,
        )

    def test_river_and_glwd_mask_dimensions_must_match(self) -> None:
        river = np.ones((2, 2), dtype=bool)
        glwd = np.ones((1, 2), dtype=np.uint8)
        with self.assertRaisesRegex(ValueError, "matching dimensions"):
            filter_river_mask_for_natural_water(river, glwd)

    def test_glwd_requires_two_dimensional_integer_classes(self) -> None:
        with self.assertRaisesRegex(ValueError, "two-dimensional"):
            map_glwd_classes(np.array([1, 2], dtype=np.uint8))
        with self.assertRaisesRegex(ValueError, "integer data type"):
            map_glwd_classes(np.array([[1.0, 2.0]], dtype=np.float32))

    def test_source_must_be_two_dimensional(self) -> None:
        with self.assertRaisesRegex(ValueError, "two-dimensional"):
            map_worldcover_classes(np.array([10, 20], dtype=np.uint8))

    def test_source_class_ids_must_be_integers(self) -> None:
        with self.assertRaisesRegex(ValueError, "integer data type"):
            map_worldcover_classes(np.array([[10.0, 20.0]], dtype=np.float32))


if __name__ == "__main__":
    unittest.main()
