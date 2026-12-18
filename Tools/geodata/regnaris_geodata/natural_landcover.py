"""Natural-only class mapping for ESA WorldCover 2021 v200."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

# Runtime codes are stable identifiers. Zero is always NoData / excluded.
NODATA = np.uint8(0)
FOREST = np.uint8(1)
SHRUBLAND = np.uint8(2)
GRASSLAND = np.uint8(3)
BARE_GROUND = np.uint8(4)
SNOW_ICE = np.uint8(5)
NATURAL_WATER = np.uint8(6)
WETLAND = np.uint8(7)
MANGROVE = np.uint8(8)
MOSS_LICHEN = np.uint8(9)
TUNDRA = np.uint8(10)
DESERT = np.uint8(11)


def map_worldcover_classes(
    source: NDArray[np.integer],
    *,
    naturalness_mask: NDArray[np.bool_] | None = None,
    bare_ground_mask: NDArray[np.bool_] | None = None,
    forest_management_mask: NDArray[np.bool_] | None = None,
    hydrography_mask: NDArray[np.bool_] | None = None,
    wetland_mask: NDArray[np.bool_] | None = None,
    climate_snow_mask: NDArray[np.bool_] | None = None,
) -> NDArray[np.uint8]:
    """Map WorldCover IDs to REGNARIS natural classes.

    Cropland (40) and built-up (50) are always excluded. Tree cover requires
    both an independent forest-management mask for unmanaged forest and an
    independent zero-human-modification mask. Shrubland, grassland, and mangroves
    require an independent naturalness mask. Permanent water and herbaceous
    wetland require a natural hydrography mask. WorldCover class 70 is an
    observed snow/ice class; an optional climate mask can filter it.
    Unknown and unverified pixels remain NoData.
    """
    values = np.asarray(source)
    if values.ndim != 2:
        raise ValueError("WorldCover source must be a two-dimensional array")
    if not np.issubdtype(values.dtype, np.integer):
        raise ValueError("WorldCover class IDs must use an integer data type")

    def checked_mask(mask: NDArray[np.bool_] | None, name: str) -> NDArray[np.bool_]:
        if mask is None:
            return np.zeros(values.shape, dtype=bool)
        result = np.asarray(mask)
        if result.shape != values.shape:
            raise ValueError(f"{name} must have the same shape as the source")
        if result.dtype != np.bool_:
            raise ValueError(f"{name} must be a boolean array")
        return result

    natural = checked_mask(naturalness_mask, "naturalness_mask")
    bare = checked_mask(bare_ground_mask, "bare_ground_mask")
    unmanaged_forest = checked_mask(forest_management_mask, "forest_management_mask")
    hydro = checked_mask(hydrography_mask, "hydrography_mask")
    wetlands = checked_mask(wetland_mask, "wetland_mask")
    snow = checked_mask(climate_snow_mask, "climate_snow_mask")

    output = np.zeros(values.shape, dtype=np.uint8)

    # Natural vegetation is accepted only where an independent naturalness
    # layer excludes plantations and managed vegetation.
    output[(values == 10) & unmanaged_forest & natural] = FOREST
    output[(values == 20) & natural] = SHRUBLAND
    output[(values == 30) & natural] = GRASSLAND
    output[(values == 95) & natural] = MANGROVE

    # Bare ground can include mines or construction. Require natural geology evidence.
    output[(values == 60) & bare] = BARE_GROUND

    # These classes need independent context to avoid false natural features.
    if climate_snow_mask is None:
        output[values == 70] = SNOW_ICE
    else:
        output[(values == 70) & snow] = SNOW_ICE
    output[(values == 80) & hydro] = NATURAL_WATER
    output[(values == 90) & wetlands] = WETLAND

    # Moss and lichen are natural vegetation classes in the source legend.
    output[values == 100] = MOSS_LICHEN
    return output


def map_glwd_classes(
    source: NDArray[np.integer],
) -> tuple[NDArray[np.bool_], NDArray[np.bool_], NDArray[np.bool_]]:
    """Return conservative natural-water, wetland, and mangrove masks.

    GLWD v2 classes 1, 2, 4, 5, and 7 are natural water. Classes 8-27 and
    29-31 are natural wetlands. Class 28 is mangrove. Salt pans (32) are
    excluded because the source does not separate natural flats from engineered
    salterns. Reservoirs (3), uncertain waterbodies (6), rice paddies (33), and
    unknown values are also excluded.
    """
    values = np.asarray(source)
    if values.ndim != 2:
        raise ValueError("GLWD source must be a two-dimensional array")
    if not np.issubdtype(values.dtype, np.integer):
        raise ValueError("GLWD class IDs must use an integer data type")

    water = np.isin(values, (1, 2, 4, 5, 7))
    wetland = np.isin(values, tuple(range(8, 28)) + (29, 30, 31))
    mangrove = values == 28
    return water, wetland, mangrove



def map_tundra_mask(
    worldcover: NDArray[np.integer],
    koppen_geiger: NDArray[np.integer] | None,
) -> NDArray[np.bool_]:
    """Identify tundra only where observed moss/lichen meets polar climate.

    WorldCover class 100 is moss and lichen. Köppen-Geiger classes 30 (ET)
    and 31 (EF) identify tundra and frost climates in the Beck et al. 2023
    1-km classification. No tundra is inferred when climate evidence is absent.
    """
    landcover = np.asarray(worldcover)
    if landcover.ndim != 2 or not np.issubdtype(landcover.dtype, np.integer):
        raise ValueError("WorldCover classes must be a two-dimensional integer array")
    if koppen_geiger is None:
        return np.zeros(landcover.shape, dtype=bool)

    climate = np.asarray(koppen_geiger)
    if climate.ndim != 2 or not np.issubdtype(climate.dtype, np.integer):
        raise ValueError("Köppen-Geiger classes must be a two-dimensional integer array")
    if climate.shape != landcover.shape:
        raise ValueError("WorldCover and Köppen-Geiger masks must have matching dimensions")
    return (landcover == 100) & np.isin(climate, (30, 31))



def map_desert_mask(
    worldcover: NDArray[np.integer],
    koppen_geiger: NDArray[np.integer] | None,
    naturalness_mask: NDArray[np.bool_] | None,
) -> NDArray[np.bool_]:
    """Identify natural desert bare ground from land-cover, climate, and pressure data.

    WorldCover class 60 identifies bare or sparsely vegetated land. It is
    classified as desert only when the Köppen-Geiger climate is BWh (6) or
    BWk (5) and an independent naturalness mask confirms zero detected human
    modification. Unknown climate or naturalness remains unclassified.
    """
    landcover = np.asarray(worldcover)
    if landcover.ndim != 2 or not np.issubdtype(landcover.dtype, np.integer):
        raise ValueError("WorldCover classes must be a two-dimensional integer array")
    if koppen_geiger is None or naturalness_mask is None:
        return np.zeros(landcover.shape, dtype=bool)

    climate = np.asarray(koppen_geiger)
    natural = np.asarray(naturalness_mask)
    if climate.ndim != 2 or not np.issubdtype(climate.dtype, np.integer):
        raise ValueError("Köppen-Geiger classes must be a two-dimensional integer array")
    if climate.shape != landcover.shape or natural.shape != landcover.shape:
        raise ValueError("desert masks must have matching dimensions")
    if natural.dtype != np.bool_:
        raise ValueError("naturalness_mask must be a boolean array")
    return (landcover == 60) & np.isin(climate, (5, 6)) & natural


def filter_river_mask_for_natural_water(
    river_mask: NDArray[np.bool_],
    glwd_classes: NDArray[np.integer] | None,
) -> NDArray[np.bool_]:
    """Remove river lines from reservoirs and other excluded GLWD classes."""
    mask = np.asarray(river_mask, dtype=bool)
    if mask.ndim != 2:
        raise ValueError("river mask must be a two-dimensional array")
    if glwd_classes is None:
        return mask.copy()

    classes = np.asarray(glwd_classes)
    if classes.ndim != 2:
        raise ValueError("GLWD source must be a two-dimensional array")
    if not np.issubdtype(classes.dtype, np.integer):
        raise ValueError("GLWD class IDs must use an integer data type")
    if classes.shape != mask.shape:
        raise ValueError("river mask and GLWD source must have matching dimensions")

    excluded_water = np.isin(classes, (3, 6, 32, 33))
    return mask & ~excluded_water
