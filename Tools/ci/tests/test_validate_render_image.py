import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import validate_render_image as validator

W, H = 640, 360


def fractal_height(seed=3):
    rng = np.random.default_rng(seed)
    field = np.zeros((H, W), dtype=np.float32)
    for octave, amplitude in enumerate((1.0, 0.5, 0.25, 0.12, 0.06)):
        cells = 4 * 2 ** octave
        coarse = rng.random((cells + 1, cells + 1)).astype(np.float32)
        ys = np.linspace(0, cells, H)
        xs = np.linspace(0, cells, W)
        y0 = np.minimum(ys.astype(int), cells - 1)
        x0 = np.minimum(xs.astype(int), cells - 1)
        fy = (ys - y0)[:, None]
        fx = (xs - x0)[None, :]
        a = coarse[np.ix_(y0, x0)]
        b = coarse[np.ix_(y0, x0 + 1)]
        c = coarse[np.ix_(y0 + 1, x0)]
        d = coarse[np.ix_(y0 + 1, x0 + 1)]
        field += amplitude * ((a * (1 - fx) + b * fx) * (1 - fy) +
                              (c * (1 - fx) + d * fx) * fy)
    return field


def hillshade(height):
    gy, gx = np.gradient(height * 40.0)
    shade = np.clip(0.55 - 0.6 * gx - 0.4 * gy, 0, 1)
    low = np.array([70, 90, 60], dtype=np.float32)
    high = np.array([190, 170, 140], dtype=np.float32)
    t = (height - height.min()) / (np.ptp(height) + 1e-6)
    color = low[None, None, :] * (1 - t[..., None]) + high[None, None, :] * t[..., None]
    return np.clip(color * (0.35 + shade[..., None]), 0, 255).astype(np.uint8)


class RenderImageValidatorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def problems(self, image):
        path = Path(self.tmp.name) / "test.png"
        Image.fromarray(image).save(path)
        return validator.evaluate(validator.measure(path))

    def test_shaded_relief_passes(self):
        self.assertEqual(self.problems(hillshade(fractal_height())), [])

    def test_blank_frame_fails(self):
        blank = np.full((H, W, 3), (14, 19, 27), dtype=np.uint8)
        self.assertTrue(self.problems(blank))

    def test_flat_uniform_terrain_fails(self):
        flat = np.full((H, W, 3), 120, dtype=np.uint8)
        flat[:H // 5] = (14, 19, 27)
        self.assertTrue(self.problems(flat))

    def test_pixel_noise_fails(self):
        noise = np.random.default_rng(1).integers(0, 255, (H, W, 3), dtype=np.uint8)
        self.assertTrue(self.problems(noise))

    def test_relief_with_speckle_fails(self):
        image = hillshade(fractal_height()).astype(np.int16)
        rng = np.random.default_rng(5)
        mask = rng.random((H, W)) < 0.06
        image[mask] += rng.integers(-90, 90, (int(mask.sum()), 1))
        self.assertTrue(any("speckle" in p for p in
                           self.problems(np.clip(image, 0, 255).astype(np.uint8))))

    def test_relief_with_horizontal_stripes_fails(self):
        image = hillshade(fractal_height()).astype(np.int16)
        stripe = np.zeros(H, dtype=np.int16)
        stripe[::3] = 60
        stripe[1::3] = -40
        image += stripe[:, None, None]
        self.assertTrue(any("banding" in p for p in
                           self.problems(np.clip(image, 0, 255).astype(np.uint8))))


if __name__ == "__main__":
    unittest.main()
