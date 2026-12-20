"""Conservative local-relief enhancement shared by Blender and Unity data tests.

Only existing high-frequency relief is sharpened, and only where the 3x3
neighbourhood is both rugged and steep. Low-relief rounded hills are preserved.
The two-sample edge fade keeps adjacent XYZ tiles identical at their borders.
"""
from __future__ import annotations

import math


def _smoothstep(edge0: float, edge1: float, value: float) -> float:
    t = max(0.0, min(1.0, (value - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def enhance_height_samples(samples, width: int, height: int) -> list[float]:
    if width < 2 or height < 2 or len(samples) != width * height:
        raise ValueError("Height samples do not match the supplied dimensions.")

    enhanced = list(samples)
    if width < 3 or height < 3:
        return enhanced

    for row in range(1, height - 1):
        north = (row - 1) * width
        middle = row * width
        south = (row + 1) * width
        for column in range(1, width - 1):
            index = middle + column
            center = samples[index]
            nw, n, ne = samples[north + column - 1:north + column + 2]
            west, east = samples[middle + column - 1], samples[middle + column + 1]
            sw, south_value, se = samples[south + column - 1:south + column + 2]
            neighborhood = (center, nw, n, ne, west, east, sw, south_value, se)
            if not all(math.isfinite(value) for value in neighborhood):
                continue

            local_mean = (4.0 * center + 2.0 * (n + south_value + east + west) +
                          nw + ne + sw + se) / 16.0
            local_range = max(neighborhood) - min(neighborhood)
            steepest = max(abs(center - n), abs(center - south_value),
                           abs(center - east), abs(center - west))
            residual = center - local_mean

            ruggedness = (_smoothstep(140.0, 360.0, local_range) *
                          _smoothstep(25.0, 120.0, steepest))
            prominence = _smoothstep(8.0, 45.0, abs(residual))
            edge_fade = max(0.0, min(
                1.0, row * 0.5, (height - 1 - row) * 0.5,
                column * 0.5, (width - 1 - column) * 0.5))
            displacement = max(-120.0, min(
                120.0, residual * 0.55 * ruggedness * prominence))
            enhanced[index] = center + displacement * edge_fade

    return enhanced
