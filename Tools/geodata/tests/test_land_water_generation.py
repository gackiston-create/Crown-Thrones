from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from generate_land_water_tiles import rasterize_tile


def polygon(west: float, south: float, east: float, north: float) -> dict:
    return {
        "type": "Polygon",
        "coordinates": [[
            [west, south], [east, south], [east, north],
            [west, north], [west, south],
        ]],
    }


class PolygonHierarchyRasterizationTests(unittest.TestCase):
    def make_layer(self, path: Path, level: int, geometries: list[dict]) -> None:
        import fiona
        schema = {"geometry": "Polygon", "properties": {}}
        with fiona.open(
            path, "w", driver="GPKG", layer=f"L{level}",
            schema=schema, crs="EPSG:4326", SPATIAL_INDEX="YES",
        ) as layer:
            for geometry in geometries:
                layer.write({"geometry": geometry, "properties": {}})

    def test_l1_to_l5_hierarchy_preserves_islands_lakes_and_antarctica(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            layers = []
            geometries = [
                [polygon(-20, -20, 20, 20)],
                [polygon(-10, -10, 10, 10)],
                [polygon(-3, -3, 3, 3)],
                [polygon(-1.2, -1.2, 1.2, 1.2)],
                [],
            ]
            for level in range(1, 6):
                path = root / f"L{level}.gpkg"
                self.make_layer(path, level, geometries[level - 1])
                layers.append(path)

            mask = rasterize_tile(layers, 0, 0, 0, 257)
            self.assertEqual(int(mask[128, 128]), 0)  # L4 pond: water
            self.assertEqual(int(mask[128, 130]), 255)  # L3 island: land (normalized R8 = 1.0)
            self.assertEqual(int(mask[128, 135]), 0)  # L2 lake: water
            self.assertEqual(int(mask[128, 142]), 255)  # L1 land: land (normalized R8 = 1.0)
            self.assertEqual(int(mask[0, 0]), 0)      # open ocean: water

    def test_antarctic_ice_front_level_five_is_included(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            layers = []
            for level in range(1, 6):
                path = root / f"L{level}.gpkg"
                features = [polygon(-60, -80, -50, -70)] if level == 5 else []
                self.make_layer(path, level, features)
                layers.append(path)
            mask = rasterize_tile(layers, 0, 0, 0, 257)
            self.assertEqual(int(mask.max()), 255)

    def test_empty_polygon_layers_produce_ocean_mask(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            layers = []
            for level in range(1, 6):
                path = root / f"L{level}.gpkg"
                self.make_layer(path, level, [])
                layers.append(path)
            mask = rasterize_tile(layers, 0, 0, 0, 17)
            self.assertEqual(int(mask.sum()), 0)


if __name__ == "__main__":
    unittest.main()
