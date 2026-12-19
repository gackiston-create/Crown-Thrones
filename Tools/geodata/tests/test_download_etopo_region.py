#!/usr/bin/env python3
"""Tests for regional NOAA ETOPO product identity and resolution provenance."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "Tools" / "geodata"))

from download_etopo_region import (  # noqa: E402
    ATTRIBUTION,
    DATASET_NAME,
    DATASET_URL,
    RESOLUTION_ARC_SECONDS,
)


class EtopoRegionalSourceTests(unittest.TestCase):
    def test_region_downloader_uses_30_arc_second_product(self) -> None:
        self.assertIn("_15s.nc", DATASET_URL)
        self.assertIn("15 Arc-Second", DATASET_NAME)
        self.assertEqual(RESOLUTION_ARC_SECONDS, 30)
        self.assertIn(DATASET_NAME, ATTRIBUTION)

    def test_region_metadata_name_is_not_global_60_second_product(self) -> None:
        self.assertNotIn("60 Arc-Second", DATASET_NAME)
        self.assertNotIn("60 Arc-Second", ATTRIBUTION)


if __name__ == "__main__":
    unittest.main()
