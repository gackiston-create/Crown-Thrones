# World elevation data plan

## Selected global source

Use **NOAA ETOPO 2022, 60 arc-second global relief** as the packaged world base.

- Global coverage, including land topography and ocean bathymetry.
- 60 arc-second grid spacing, approximately 1.85 km at the equator.
- GeoTIFF source, WGS 84 geographic coordinates (EPSG:4326).
- Vertical reference: EGM2008.
- Data type: Digital Terrain Model (DTM), with vegetation canopy and buildings removed.
- Licence: CC0 1.0 Universal.
- DOI: 10.25921/fd45-gt74.

The 60 arc-second grid is a practical global base for the 1.5 GB mobile data budget. The cloud workflow generates an XYZ pyramid from zoom 0 to zoom 6. The original source raster is not included in the APK.

Use **Copernicus DEM GLO-30 Public** as an optional regional detail source in later releases. It has approximately 30 m spacing but is a DSM, not a bare-earth DTM, and a small subset of countries is not available in the public bucket. Do not treat it as complete global coverage.

Official source and download:
https://www.ncei.noaa.gov/products/etopo-global-relief-model

ETOPO 2022 user guide:
https://www.ngdc.noaa.gov/mgg/global/relief/ETOPO2022/docs/1.2%20ETOPO%202022%20User%20Guide.pdf

Official sources:
- https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM
- https://documentation.dataspace.copernicus.eu/APIs/SentinelHub/Data/DEM/resources/license/License-COPDEM-30.pdf

## Required attribution and licence notice

ETOPO 2022 is CC0 1.0 Universal. Keep this citation in the game credits and data manifest:

> NOAA National Centers for Environmental Information. 2022: ETOPO 2022 15 Arc-Second Global Relief Model. DOI: 10.25921/fd45-gt74.

The 60 arc-second product is a downsampled ETOPO 2022 global grid. Retain the source URL, product resolution, vertical datum, and checksum in the generated source manifest.

If Copernicus GLO-30 is added later, include its separate product-specific attribution and licence notice. Do not mix the Copernicus notice with ETOPO data.

## Data-volume strategy

A global 30 m raster is too large for a 2 GB mobile package. Do not try to place every source pixel in the APK.

Use a multi-resolution pyramid:
1. A compact, global overview at low zoom.
2. A progressively finer global terrain layer at medium zoom.
3. High-resolution regional tiles at close zoom, delivered as optional downloadable data and kept in a bounded local cache.
4. Keep the RGHT tile format and manifest stable across local and downloaded data.

The cloud workflow downloads ETOPO 2022, generates the global RGHT pyramid, checks the 1.5 GB data budget, and uploads a short-lived artifact. The Android job places that artifact in `Assets/StreamingAssets/WorldData`. The Unity runtime reads the manifest and tiles from StreamingAssets when no persistent copy exists.

## Source preparation rules

- Keep the original downloaded products unchanged.
- Record product ID, release, acquisition/source date, CRS, vertical datum, pixel scale, and attribution.
- Inspect source coverage and NoData before tiling.
- Mosaic adjacent one-degree cells with a consistent pixel alignment.
- Split source rasters that cross the antimeridian.
- ETOPO uses the compound WGS 84 + EGM2008 CRS (EPSG:9518). The tiler uses its WGS 84 horizontal component for projection and preserves the elevation values as EGM2008 metres.
- If Copernicus GLO-30 is added, do not relabel its EGM2008 heights as EGM96 or ellipsoidal height.
- Preserve NoData as NaN.
- Run the RGHT generator and manifest validator.
- Compare shared tile edges before packaging.
- Keep source archives and intermediate mosaics outside the Android APK.

## Release gate

A terrain release is not ready until:
- The source dataset and licence metadata are recorded.
- The manifest contains real tiles.
- Tile files pass SHA-256 and RGHT CRC32 checks.
- Adjacent tile edges match within the chosen tolerance.
- NoData and coastline behaviour are inspected.
- The package and runtime cache stay within their memory and storage budgets.
