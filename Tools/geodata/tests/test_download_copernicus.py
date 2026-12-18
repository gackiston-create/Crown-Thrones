#!/usr/bin/env python3
"""Tests for Copernicus one-degree tile selection."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "Tools" / "geodata"))

from download_copernicus_tiles import (  # noqa: E402
    intersects_bbox,
    parse_tile_bounds,
    split_bbox,
)


class CopernicusTileSelectionTests(unittest.TestCase):
    def test_northern_eastern_tile_bounds(self) -> None:
        self.assertEqual(
            parse_tile_bounds("Copernicus_DSM_COG_10_N00_00_E006_00_DEM"),
            (6.0, 0.0, 7.0, 1.0),
        )

    def test_southern_western_tile_bounds(self) -> None:
        self.assertEqual(
            parse_tile_bounds("Copernicus_DSM_COG_30_S01_00_W001_00_DEM"),
            (-1.0, -1.0, 0.0, 0.0),
        )

    def test_south_pole_and_date_line_tile_bounds(self) -> None:
        self.assertEqual(
            parse_tile_bounds("Copernicus_DSM_COG_30_S90_00_W180_00_DEM"),
            (-180.0, -90.0, -179.0, -89.0),
        )

    def test_invalid_folder_is_ignored(self) -> None:
        self.assertIsNone(parse_tile_bounds("not-a-copernicus-tile"))

    def test_antimeridian_bbox_splits_into_two_parts(self) -> None:
        self.assertEqual(
            split_bbox(170.0, -10.0, -170.0, 10.0),
            [(170.0, -10.0, 180.0, 10.0), (-180.0, -10.0, -170.0, 10.0)],
        )

    def test_bbox_intersection_excludes_touching_edge(self) -> None:
        tile = (0.0, 0.0, 1.0, 1.0)
        self.assertTrue(intersects_bbox(tile, (0.5, 0.5, 1.5, 1.5)))
        self.assertFalse(intersects_bbox(tile, (1.0, 0.0, 2.0, 1.0)))


if __name__ == "__main__":
    unittest.main()
