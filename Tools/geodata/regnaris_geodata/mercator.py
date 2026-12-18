"""Web Mercator XYZ helpers for the REGNARIS data pipeline.

These functions address tiles and convert coordinates. Web Mercator is not
suitable for accurate area or distance measurement at high latitudes.
"""

from __future__ import annotations

import math
from typing import Tuple

EARTH_RADIUS_METRES = 6_378_137.0
MAX_MERCATOR_LATITUDE = 85.0511287798066
WORLD_HALF_WIDTH_METRES = math.pi * EARTH_RADIUS_METRES


def _validate_zoom(zoom: int) -> None:
    if isinstance(zoom, bool) or not isinstance(zoom, int) or not 0 <= zoom <= 30:
        raise ValueError("zoom must be an integer in the range [0, 30]")


def _upper_exclusive_index(value: float) -> int:
    nearest_integer = round(value)
    if math.isclose(value, nearest_integer, rel_tol=0.0, abs_tol=1e-12):
        value = float(nearest_integer)
    return math.ceil(value) - 1


def lon_lat_to_web_mercator(longitude: float, latitude: float) -> Tuple[float, float]:
    if not math.isfinite(longitude) or not math.isfinite(latitude):
        raise ValueError("longitude and latitude must be finite")
    if not -180.0 <= longitude <= 180.0:
        raise ValueError("longitude must be in the range [-180, 180]")
    if not -90.0 <= latitude <= 90.0:
        raise ValueError("latitude must be in the range [-90, 90]")

    clamped_latitude = max(-MAX_MERCATOR_LATITUDE, min(MAX_MERCATOR_LATITUDE, latitude))
    longitude_radians = math.radians(longitude)
    latitude_radians = math.radians(clamped_latitude)
    easting = EARTH_RADIUS_METRES * longitude_radians
    northing = EARTH_RADIUS_METRES * math.log(
        math.tan((math.pi * 0.25) + (latitude_radians * 0.5))
    )
    return easting, northing


def lon_lat_to_tile(longitude: float, latitude: float, zoom: int) -> Tuple[int, int]:
    _validate_zoom(zoom)
    if not math.isfinite(longitude) or not math.isfinite(latitude):
        raise ValueError("longitude and latitude must be finite")
    if not -180.0 <= longitude <= 180.0:
        raise ValueError("longitude must be in the range [-180, 180]")
    if not -90.0 <= latitude <= 90.0:
        raise ValueError("latitude must be in the range [-90, 90]")

    count = 1 << zoom
    clamped_latitude = max(-MAX_MERCATOR_LATITUDE, min(MAX_MERCATOR_LATITUDE, latitude))
    x_value = ((longitude + 180.0) / 360.0) * count
    latitude_radians = math.radians(clamped_latitude)
    tangent = math.tan(latitude_radians)
    asinh_value = math.log(tangent + math.sqrt((tangent * tangent) + 1.0))
    y_value = (1.0 - (asinh_value / math.pi)) * 0.5 * count

    x = min(count - 1, max(0, int(math.floor(x_value))))
    y = min(count - 1, max(0, int(math.floor(y_value))))
    return x, y


def tile_bounds(x: int, y: int, zoom: int) -> Tuple[float, float, float, float]:
    _validate_zoom(zoom)
    count = 1 << zoom
    if isinstance(x, bool) or not isinstance(x, int) or not 0 <= x < count:
        raise ValueError("x is outside this zoom level")
    if isinstance(y, bool) or not isinstance(y, int) or not 0 <= y < count:
        raise ValueError("y is outside this zoom level")

    west = (x / count * 360.0) - 180.0
    east = ((x + 1) / count * 360.0) - 180.0

    def latitude_for_row(row: int) -> float:
        mercator_y = math.pi * (1.0 - (2.0 * row / count))
        return math.degrees(math.atan(math.sinh(mercator_y)))

    return west, latitude_for_row(y + 1), east, latitude_for_row(y)


def tile_bounds_mercator(x: int, y: int, zoom: int) -> Tuple[float, float, float, float]:
    _validate_zoom(zoom)
    count = 1 << zoom
    if isinstance(x, bool) or not isinstance(x, int) or not 0 <= x < count:
        raise ValueError("x is outside this zoom level")
    if isinstance(y, bool) or not isinstance(y, int) or not 0 <= y < count:
        raise ValueError("y is outside this zoom level")

    tile_span = (2.0 * WORLD_HALF_WIDTH_METRES) / count
    left = -WORLD_HALF_WIDTH_METRES + (x * tile_span)
    right = left + tile_span
    top = WORLD_HALF_WIDTH_METRES - (y * tile_span)
    bottom = top - tile_span
    return left, bottom, right, top


def mercator_bounds_to_tile_range(
    left: float,
    bottom: float,
    right: float,
    top: float,
    zoom: int,
) -> Tuple[int, int, int, int]:
    """Return inclusive XYZ tile range (x_min, y_min, x_max, y_max)."""
    _validate_zoom(zoom)
    if not all(math.isfinite(value) for value in (left, bottom, right, top)):
        raise ValueError("bounds must be finite")
    if left >= right or bottom >= top:
        raise ValueError("bounds must have positive width and height")

    world = WORLD_HALF_WIDTH_METRES
    left = max(-world, min(world, left))
    right = max(-world, min(world, right))
    bottom = max(-world, min(world, bottom))
    top = max(-world, min(world, top))
    if left >= right or bottom >= top:
        raise ValueError("bounds do not intersect the Web Mercator world")

    count = 1 << zoom
    span = (2.0 * world) / count

    x_min = math.floor((left + world) / span)
    x_max = _upper_exclusive_index((right + world) / span)
    y_min = math.floor((world - top) / span)
    y_max = _upper_exclusive_index((world - bottom) / span)

    x_min = min(count - 1, max(0, x_min))
    x_max = min(count - 1, max(0, x_max))
    y_min = min(count - 1, max(0, y_min))
    y_max = min(count - 1, max(0, y_max))

    if x_min > x_max or y_min > y_max:
        raise ValueError("bounds do not contain a tile at this zoom")
    return x_min, y_min, x_max, y_max
