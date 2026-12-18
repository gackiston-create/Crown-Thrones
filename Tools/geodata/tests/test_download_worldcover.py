#!/usr/bin/env python3
"""Tests for ESA WorldCover source tile selection."""

from __future__ import annotations

import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch
import json
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "Tools" / "geodata"))

from download_worldcover_tiles import (  # noqa: E402
    build,
    intersects_bbox,
    parse_tile_bounds,
)


class WorldCoverDownloaderTests(unittest.TestCase):
    def test_tile_name_decodes_north_east_bounds(self) -> None:
        self.assertEqual(
            parse_tile_bounds("ESA_WorldCover_10m_2021_v200_N51E015_Map.tif"),
            (15.0, 51.0, 18.0, 54.0),
        )

    def test_tile_name_decodes_south_west_bounds(self) -> None:
        self.assertEqual(
            parse_tile_bounds("ESA_WorldCover_10m_2021_v200_S48W123_Map.tif"),
            (-123.0, -48.0, -120.0, -45.0),
        )

    def test_invalid_tile_name_is_ignored(self) -> None:
        self.assertIsNone(parse_tile_bounds("not-a-worldcover-tile.tif"))

    def test_regular_bbox_intersection(self) -> None:
        tile = (15.0, 51.0, 18.0, 54.0)
        self.assertTrue(intersects_bbox(tile, (16.0, 52.0, 17.0, 53.0)))
        self.assertFalse(intersects_bbox(tile, (20.0, 52.0, 21.0, 53.0)))

    def test_remote_only_mode_writes_cog_urls_without_downloading(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            args = SimpleNamespace(
                workers=1,
                max_tiles=10,
                bbox=None,
                output=temporary,
                remote_only=True,
            )
            objects = [{
                "key": "v200/2021/map/ESA_WorldCover_10m_2021_v200_N51E015_Map.tif",
                "size": 123456,
                "etag": "etag-value",
            }]
            with patch("download_worldcover_tiles.list_worldcover_keys", return_value=objects):
                manifest_path = build(args)

            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            tile = manifest["tiles"][0]
            self.assertEqual(tile["status"], "remote")
            self.assertEqual(tile["size"], 123456)
            self.assertTrue(tile["url"].startswith("https://esa-worldcover.s3.eu-central-1.amazonaws.com/"))
            self.assertNotIn("sha256", tile)

    def test_antimeridian_bbox_intersection(self) -> None:
        western_tile = (175.0, -5.0, 178.0, -2.0)
        eastern_tile = (-179.0, -5.0, -176.0, -2.0)
        middle_tile = (10.0, -5.0, 13.0, -2.0)
        bbox = (170.0, -10.0, -170.0, 0.0)
        self.assertTrue(intersects_bbox(western_tile, bbox))
        self.assertTrue(intersects_bbox(eastern_tile, bbox))
        self.assertFalse(intersects_bbox(middle_tile, bbox))


if __name__ == "__main__":
    unittest.main()
