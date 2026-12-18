# World elevation data plan

## Selected global source

Use a two-level source plan:

- **Copernicus DEM GLO-90** is the global land-height base. It has worldwide coverage at 90 m.
- **Copernicus DEM GLO-30 Public** supplies higher detail where its public tile coverage exists. A small subset of countries is not released in the public bucket. Do not treat it as complete global coverage.

Both products use WGS 84 geographic coordinates and EGM2008 heights. The public AWS buckets provide Cloud Optimized GeoTIFF tiles and allow anonymous access. No AWS account or CDSE login is needed for these public buckets. The bucket names are `copernicus-dem-90m` and `copernicus-dem-30m` in `eu-central-1`.

Both products are Digital Surface Models (DSM), not bare-earth DTMs. They can include the tops of buildings and vegetation. The rendering layer must not describe them as pure ground-height data.

Official AWS Open Data registry:
https://registry.opendata.aws/copernicus-dem/

Dataset readme and tile naming:
https://copernicus-dem-90m.s3.amazonaws.com/readme.html

Official sources:
- https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM
- https://documentation.dataspace.copernicus.eu/APIs/SentinelHub/Data/DEM/resources/license/License-COPDEM-30.pdf

## Required attribution and licence notice

When distributing source data or modified data, include this notice in the game credits and in the data package:

> © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved.

For adapted data, also include:

> produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved.

A distribution notice must also state:

> The organisations in charge of the Copernicus programme by law or by delegation do not incur any liability for any use of the Copernicus WorldDEM-30.

The game must not imply that Copernicus, ESA, DLR, or Airbus endorses REGNARIS.

## Data-volume strategy

A global 30 m raster is too large for a 2 GB mobile package. Do not try to place every source pixel in the APK.

Use a multi-resolution pyramid:
1. A compact, global overview at low zoom.
2. A progressively finer global terrain layer at medium zoom.
3. High-resolution regional tiles at close zoom, delivered as optional downloadable data and kept in a bounded local cache.
4. Keep the RGHT tile format and manifest stable across local and downloaded data.

The current generator can build a pyramid from a prepared GeoTIFF. It does not yet download source products, mosaic the global source, or provide a tile CDN. Those are separate production tasks. Never label the current empty manifest as real-world terrain data.

## Source preparation rules

- Keep the original downloaded products unchanged.
- Record product ID, release, acquisition/source date, CRS, vertical datum, pixel scale, and attribution.
- Inspect source coverage and NoData before tiling.
- Mosaic adjacent one-degree cells with a consistent pixel alignment.
- Split source rasters that cross the antimeridian.
- Use EGM2008 for the Copernicus GLO-30 vertical datum. Do not relabel it as EGM96 or ellipsoidal height.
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
