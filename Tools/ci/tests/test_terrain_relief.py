import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terrain_relief import enhance_height_samples


class TerrainReliefTests(unittest.TestCase):
    def test_rolling_hill_remains_rounded(self):
        size = 9
        hill = [
            250.0 - 5.0 * ((x - 4) ** 2 + (z - 4) ** 2)
            for z in range(size) for x in range(size)
        ]
        self.assertEqual(hill, enhance_height_samples(hill, size, size))

    def test_prominent_peak_is_sharpened_but_border_peak_is_unchanged(self):
        size = 9
        mountain = [0.0] * (size * size)
        mountain[4 * size + 4] = 500.0
        mountain[0] = 500.0
        enhanced = enhance_height_samples(mountain, size, size)
        self.assertGreater(enhanced[4 * size + 4], 500.0)
        self.assertEqual(500.0, enhanced[0])
        self.assertEqual(0.0, enhanced[-1])

    def test_monotonic_slope_without_a_summit_is_not_sharpened(self):
        size = 9
        slope = [x * 110.0 + z * 35.0 for z in range(size) for x in range(size)]
        self.assertEqual(slope, enhance_height_samples(slope, size, size))

    def test_nodata_is_preserved_and_blocks_local_enhancement(self):
        size = 9
        samples = [0.0] * (size * size)
        samples[4 * size + 4] = 500.0
        samples[3 * size + 3] = float("nan")
        enhanced = enhance_height_samples(samples, size, size)
        self.assertTrue(math.isnan(enhanced[3 * size + 3]))
        self.assertEqual(samples[4 * size + 4], enhanced[4 * size + 4])

    def test_invalid_dimensions_are_rejected(self):
        with self.assertRaises(ValueError):
            enhance_height_samples([0.0, 1.0], 3, 3)


if __name__ == "__main__":
    unittest.main()
