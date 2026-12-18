# REGNARIS natural land-cover specification

## Candidate source

- Dataset: ESA WorldCover 2021 v200.
- Provider: ESA WorldCover consortium.
- Reference year: 2021.
- Resolution: 10 m at the equator.
- CRS: EPSG:4326.
- Delivery: 3 x 3 degree Cloud-Optimized GeoTIFF tiles.
- License: Creative Commons Attribution 4.0 International.
- DOI: https://doi.org/10.5281/zenodo.7254221
- Official access and attribution: https://esa-worldcover.org/en/data-access
- Product manual: https://worldcover2021.esa.int/data/docs/WorldCover_PUM_V2.0.pdf

Required map attribution:

> © ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium

The source contains 2,651 tiles. Its global source collection is about 117 GB. Do not copy the full source collection into the Android package. Process tiles into a compact, multi-resolution categorical layer.

## Natural-only class policy

WorldCover class values are categorical identifiers. Do not interpolate them as continuous elevation values.

| Value | Source class | REGNARIS policy |
|---:|---|---|
| 10 | Tree cover | Forest candidate. Do not render until a naturalness or plantation exclusion mask is available. |
| 20 | Shrubland | Natural shrub candidate. Validate against regional ecology before rendering. |
| 30 | Grassland | Natural grass candidate. Validate against regional ecology before rendering. |
| 40 | Cropland | Exclude. Never render cultivated fields or crop patterns. |
| 50 | Built-up | Exclude. Never render buildings or settlements. |
| 60 | Bare / sparse vegetation | Natural bare-ground candidate. Use with terrain and geology checks. |
| 70 | Snow and ice | Snow/ice candidate. Combine with climate and independent snow/ice data. |
| 80 | Permanent water bodies | Do not accept as natural water by itself. A source class can include engineered reservoirs. Require a natural hydrography mask. |
| 90 | Herbaceous wetland | Wetland candidate. Validate with an independent wetland or hydrography source. |
| 95 | Mangroves | Natural mangrove candidate. Keep the coastal and tidal context. |
| 100 | Moss and lichen | Natural tundra / sparse vegetation candidate. Validate by climate zone. |

## Runtime class identifiers

The Python preparation module is `Tools/geodata/regnaris_geodata/natural_landcover.py`. It maps the source IDs to compact one-byte runtime IDs:

| Runtime ID | Class |
|---:|---|
| 0 | NoData or excluded |
| 1 | Forest |
| 2 | Shrubland |
| 3 | Grassland |
| 4 | Bare ground |
| 5 | Snow / ice |
| 6 | Natural water |
| 7 | Wetland |
| 8 | Mangrove |
| 9 | Moss / lichen |

The mapping function blocks tree cover, shrubland, grassland, and mangrove unless a naturalness mask is supplied. It blocks permanent water and wetland unless a hydrography mask is supplied. It blocks snow/ice unless a climate or observation mask is supplied. It always blocks cropland and built-up classes. Unit tests cover these rules. This module does not yet download, tile, or render the source data.

## Strict content rules

- Cropland and built-up classes are always removed from rendered output.
- Unknown, invalid, and excluded classes map to NoData. They must not be assigned a natural biome by guesswork.
- Tree cover does not prove that a forest is natural. Plantations must not be silently presented as natural forest.
- A land-cover class is not a complete biome model. Climate, elevation, moisture, and regional ecology must inform the final biome mapping.
- Permanent water is not accepted as a natural lake or river until it is checked against natural hydrography.
- Snow and ice must use observation and climate context. Elevation alone is not sufficient.
- WorldCover 2021 does not provide complete coverage of Antarctica and is limited in the far north. Preserve those coverage gaps as NoData.
- Keep source year, product version, license, attribution, CRS, tile identity, checksums, class mapping, resampling method, and NoData policy in every derived dataset manifest.

## Runtime target

The runtime layer must be a compact categorical pyramid aligned to the RGHT terrain XYZ tile scheme. Use nearest-neighbour or class-area aggregation. Never use bilinear or cubic interpolation on class identifiers.

The initial package target is a one-byte class index per sample, with a documented mapping table. The data generator must:
1. verify the WorldCover source manifest and tile checksums;
2. preserve the 11 source class values until policy filtering;
3. map excluded or unverified classes to NoData;
4. align categorical samples to terrain tile edges;
5. generate each zoom from source data, not from already resampled lower zooms where that would accumulate class drift;
6. write a source and processing manifest with attribution and license;
7. validate class values, NoData coverage, tile-edge agreement, and package size.

Do not mark vegetation or biome rendering complete until a derived dataset has passed these checks and has been visually tested in Unity.
