"""REGNARIS geospatial preparation utilities."""

from .mercator import (
    MAX_MERCATOR_LATITUDE,
    WORLD_HALF_WIDTH_METRES,
    lon_lat_to_tile,
    lon_lat_to_web_mercator,
    mercator_bounds_to_tile_range,
    tile_bounds,
    tile_bounds_mercator,
)

__all__ = [
    "MAX_MERCATOR_LATITUDE",
    "WORLD_HALF_WIDTH_METRES",
    "lon_lat_to_tile",
    "lon_lat_to_web_mercator",
    "mercator_bounds_to_tile_range",
    "tile_bounds",
    "tile_bounds_mercator",
]
