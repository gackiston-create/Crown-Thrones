"""Peak-aware relief enhancement shared by Blender and Unity validation.

Only sharp local summits and basins in genuinely rugged terrain are accentuated.
Rounded hills and monotonic slopes remain unchanged. A two-sample edge fade
keeps adjacent tiles' shared height samples identical.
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

            local_min = min(neighborhood)
            local_max = max(neighborhood)
            is_summit = center >= local_max - 8.0
            is_basin = center <= local_min + 8.0
            if not (is_summit or is_basin):
                continue

            local_mean = (4.0 * center + 2.0 * (n + south_value + east + west) +
                          nw + ne + sw + se) / 16.0
            local_range = local_max - local_min
            steepest = max(abs(center - n), abs(center - south_value),
                           abs(center - east), abs(center - west))
            residual = center - local_mean

            ruggedness = (_smoothstep(220.0, 520.0, local_range) *
                          _smoothstep(40.0, 150.0, steepest))
            prominence = _smoothstep(20.0, 80.0, abs(residual))
            edge_fade = max(0.0, min(
                1.0, row * 0.5, (height - 1 - row) * 0.5,
                column * 0.5, (width - 1 - column) * 0.5))
            displacement = max(-70.0, min(
                70.0, residual * 0.32 * ruggedness * prominence))
            enhanced[index] = center + displacement * edge_fade

    return enhanced
