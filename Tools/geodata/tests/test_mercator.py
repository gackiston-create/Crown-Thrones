import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from regnaris_geodata.mercator import (
    MAX_MERCATOR_LATITUDE,
    WORLD_HALF_WIDTH_METRES,
    lon_lat_to_tile,
    lon_lat_to_web_mercator,
    mercator_bounds_to_tile_range,
    tile_bounds,
    tile_bounds_mercator,
)


class WebMercatorTests(unittest.TestCase):
    def test_zoom_zero_has_one_tile(self):
        self.assertEqual(lon_lat_to_tile(0.0, 0.0, 0), (0, 0))
        self.assertEqual(lon_lat_to_tile(-180.0, -90.0, 0), (0, 0))
        self.assertEqual(lon_lat_to_tile(180.0, 90.0, 0), (0, 0))

    def test_equator_and_prime_meridian(self):
        self.assertEqual(lon_lat_to_tile(0.0, 0.0, 2), (2, 2))

    def test_antimeridian_is_clamped_to_last_column(self):
        self.assertEqual(lon_lat_to_tile(180.0, 0.0, 3), (7, 4))
        self.assertEqual(lon_lat_to_tile(-180.0, 0.0, 3), (0, 4))

    def test_latitude_is_clamped_to_mercator_limit(self):
        self.assertEqual(lon_lat_to_tile(0.0, 90.0, 4)[1], 0)
        self.assertEqual(lon_lat_to_tile(0.0, -90.0, 4)[1], 15)

    def test_projected_origin_is_zero(self):
        easting, northing = lon_lat_to_web_mercator(0.0, 0.0)
        self.assertAlmostEqual(easting, 0.0, places=8)
        self.assertAlmostEqual(northing, 0.0, places=8)

    def test_projected_world_width(self):
        west, _ = lon_lat_to_web_mercator(-180.0, 0.0)
        east, _ = lon_lat_to_web_mercator(180.0, 0.0)
        self.assertAlmostEqual(east - west, 2.0 * math.pi * 6378137.0, places=5)

    def test_tile_bounds_are_ordered(self):
        west, south, east, north = tile_bounds(1, 1, 2)
        self.assertLess(west, east)
        self.assertLess(south, north)
        self.assertEqual(west, -90.0)
        self.assertEqual(east, 0.0)

    def test_projected_tile_bounds_are_contiguous(self):
        left, bottom, right, top = tile_bounds_mercator(0, 0, 1)
        next_left, _, _, _ = tile_bounds_mercator(1, 0, 1)
        self.assertAlmostEqual(left, -WORLD_HALF_WIDTH_METRES)
        self.assertAlmostEqual(right, next_left)
        self.assertAlmostEqual(top, WORLD_HALF_WIDTH_METRES)
        self.assertLess(bottom, top)

    def test_bounds_to_tiles_single_tile(self):
        left, bottom, right, top = tile_bounds_mercator(1, 1, 2)
        self.assertEqual(
            mercator_bounds_to_tile_range(left, bottom, right, top, 2),
            (1, 1, 1, 1),
        )

    def test_bounds_on_tile_edges_do_not_add_extra_tiles(self):
        left, bottom, right, top = tile_bounds_mercator(0, 0, 2)
        self.assertEqual(
            mercator_bounds_to_tile_range(left, bottom, right, top, 2),
            (0, 0, 0, 0),
        )


    def test_antimeridian_bounds_remain_valid(self):
        left, bottom, right, top = tile_bounds_mercator(0, 1, 2)
        self.assertLess(left, right)
        self.assertLess(bottom, top)

    def test_invalid_zoom_rejected(self):
        for zoom in (-1, 31, 1.5, True):
            with self.subTest(zoom=zoom):
                with self.assertRaises(ValueError):
                    lon_lat_to_tile(0.0, 0.0, zoom)

    def test_invalid_coordinates_rejected(self):
        with self.assertRaises(ValueError):
            lon_lat_to_tile(181.0, 0.0, 2)
        with self.assertRaises(ValueError):
            lon_lat_to_tile(0.0, float("nan"), 2)

    def test_mercator_limit_constant(self):
        self.assertAlmostEqual(MAX_MERCATOR_LATITUDE, 85.0511287798066)


if __name__ == "__main__":
    unittest.main()
