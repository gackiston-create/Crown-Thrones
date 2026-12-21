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
    latitude_chunk_ranges,
)


class EtopoRegionalSourceTests(unittest.TestCase):
    def test_region_downloader_uses_15_arc_second_product(self) -> None:
        self.assertIn("_15s.nc", DATASET_URL)
        self.assertIn("15 Arc-Second", DATASET_NAME)
        self.assertEqual(RESOLUTION_ARC_SECONDS, 15)
        self.assertIn(DATASET_NAME, ATTRIBUTION)

    def test_default_latitude_chunks_are_bounded_and_gap_free(self) -> None:
        chunks = latitude_chunk_ranges(-2.0, 2.0)
        self.assertGreater(len(chunks), 1)
        self.assertGreaterEqual(chunks[0][2], -2.0)
        self.assertLessEqual(chunks[-1][3], 2.0)
        for current, following in zip(chunks, chunks[1:]):
            self.assertEqual(current[1] + 1, following[0])
        for row_start, row_stop, _south, _north in chunks:
            self.assertGreaterEqual(row_stop, row_start)
            self.assertLessEqual(row_stop - row_start + 1, 256)

    def test_custom_chunk_size_is_respected(self) -> None:
        chunks = latitude_chunk_ranges(-2.0, 2.0, max_rows=128)
        self.assertGreater(len(chunks), 1)
        for row_start, row_stop, _south, _north in chunks:
            self.assertLessEqual(row_stop - row_start + 1, 128)

    def test_region_metadata_name_is_not_global_60_second_product(self) -> None:
        self.assertNotIn("60 Arc-Second", DATASET_NAME)
        self.assertNotIn("60 Arc-Second", ATTRIBUTION)


if __name__ == "__main__":
    unittest.main()
