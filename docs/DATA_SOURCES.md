# REGNARIS elevation data sources

This document records the intended source data, source-specific limitations, and the rules that apply before source data enters the runtime dataset.

## Primary global sources

### GEBCO_2026 Grid

- Provider: GEBCO.
- Product: GEBCO_2026 global land-and-ocean terrain model.
- Grid spacing: 15 arc seconds.
- Dimensions: 43,200 rows by 86,400 columns.
- Registration: pixel-centre registered.
- Horizontal reference: WGS 84.
- Vertical reference: generally mean sea level, but some shallow-water source regions can use a different vertical datum.
- Source lineage: heterogeneous elevation and bathymetry sources. The TID grid records source-type information.
- Official product page: https://www.gebco.net/data-products-gridded-bathymetry-data/gebco2026-grid

The global NetCDF4 grid is a large source asset. It must not be copied directly into the Android application. Use it as a base source for global land/ocean continuity and bathymetry. Keep the TID grid with the processing record. The nominal grid spacing does not mean every cell has independent measurement at that resolution.

GEBCO is public domain and can be adapted and used commercially. The project must acknowledge the source, must not imply GEBCO endorsement, and must not misrepresent the data. GEBCO states that its grid must not be used for navigation or safety at sea.

Suggested acknowledgement:

"Made with GEBCO_2026 Grid, GEBCO."

### Copernicus DEM GLO-90

- Provider: Copernicus / European Union and ESA; WorldDEM supplied by DLR and Airbus.
- Product: Copernicus DEM GLO-90.
- Coverage: worldwide land coverage.
- Grid spacing: 3 arc seconds, nominally 90 metres.
- Product type: Digital Surface Model (DSM), not a bare-earth Digital Terrain Model.
- Vertical reference: EGM2008.
- Horizontal reference: WGS 84 geographic coordinates.
- Official product page: https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM
- Access: registered public users can download GLO-90 through Copernicus Data Space Ecosystem.
- Licence: free and open under the GLO-90 licence. The required source notice must be included when data is distributed.

Required notice when distributing adapted Copernicus GLO-90 data:

"produced using Copernicus WorldDEM-90 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved"

Copernicus DEM includes the top reflective surface, including vegetation, buildings, and infrastructure. It is not a bare-earth terrain model. Do not treat those features as ground elevation or use this source alone to generate final forests, buildings, or settlement assets.

## Vertical datum and seam policy

Do not merge GEBCO and Copernicus elevations by simply selecting the higher-resolution value. GEBCO is generally referenced to mean sea level, with regional exceptions. Copernicus GLO-90 uses EGM2008. A vertical datum transformation or a verified local offset is required before blending source elevations.

Every processed tile must retain:
- source product and release;
- source tile or source file identifiers;
- horizontal CRS;
- vertical datum and unit;
- scale and offset from the source raster;
- resampling method;
- source checksum;
- processing version;
- NoData and coverage information.

Do not hide unknown datum information. Reject a tile when its vertical datum or elevation unit cannot be verified.

## Runtime processing policy

1. Keep original downloads outside the Unity project and outside Git.
2. Keep source attribution and licence files with the source-data archive.
3. Reproject and process data in the host-side Python/GDAL pipeline.
4. Generate the runtime RGHT XYZ tiles and SHA-256 manifest.
5. Validate tile boundaries, NoData masks, min/max metadata, CRC32, and manifest checksums.
6. Retain the source TID/quality metadata for confidence and provenance.
7. Package only the selected runtime tiles and required metadata for Android.

The current RGHT generator can reproject a source DEM and create compressed runtime tiles. It does not yet perform a datum transformation, merge GEBCO with Copernicus, or automatically interpret source quality layers. Those steps must be implemented and validated before the global dataset is accepted.

## Size budget

The target application budget is approximately 1.5 GB, with a 2 GB maximum target. This is a package budget, not permission to reduce source accuracy without measurement.

Do not solve the size limit by silently dropping close-range terrain. Generate a multi-resolution pyramid, measure the compressed output, and preserve the best available source resolution in regions where the source data supports it. Keep raw source data separate from runtime data.


## Natural land-cover source

### ESA WorldCover 2021 v200

- Provider: ESA WorldCover consortium.
- Reference year: 2021.
- Resolution: 10 m at the equator.
- Coverage: global land, with known gaps in Antarctica and the far north.
- Format: 3 x 3 degree Cloud-Optimized GeoTIFF tiles in EPSG:4326.
- License: Creative Commons Attribution 4.0 International.
- DOI: https://doi.org/10.5281/zenodo.7254221
- Official access and attribution: https://esa-worldcover.org/en/data-access
- Product manual: https://worldcover2021.esa.int/data/docs/WorldCover_PUM_V2.0.pdf

Required attribution:

"© ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium"

WorldCover has 11 classes. Cropland (40) and built-up (50) must be excluded. Tree cover (10) does not distinguish natural forest from plantations. Permanent water (80) can include engineered reservoirs. These classes must not be presented as confirmed natural features without additional validation. Snow/ice and wetland classes also require climate or hydrography checks.

The source collection is about 117 GB. It must be reduced to a compact categorical pyramid before Android packaging. Class IDs must use nearest-neighbour or area-based categorical aggregation, never bilinear or cubic interpolation. Unknown and excluded classes remain NoData.

The implementation rules and full class mapping are in [NATURAL_LANDCOVER_SPEC.md](NATURAL_LANDCOVER_SPEC.md). The source is a candidate for the natural land-cover layer. It is not yet integrated into the runtime dataset.


## Unmanaged forest mask

The candidate source is the Global Forest Management Type Map at 10 m Resolution for 2020, version 1. It is an experimental product with two global parts:

- Americas: https://doi.org/10.5281/zenodo.20396569
- Europe, Asia, Africa, Australia, and Oceania: https://doi.org/10.5281/zenodo.20426234
- License: CC BY 4.0.
- Class 11 means naturally regenerating forest with no visible signs of management.
- Class 20 describes naturally regenerated forest with visible human activity. REGNARIS excludes it from the strict unmanaged forest mask.
- Planted forests, plantations, rubber, oil palm, tree crops, agroforestry, and other tree cover are excluded.

The 10 m regional files are separate products. They are not the source used by the current global pipeline. The current pipeline uses the global 100 m 2020 product documented below. All forest-management rasters are source processing inputs only. They must not be copied to the Android package. The natural tile generator accepts the global source with `--forest-management`, uses only class 11, and also requires GHM v3 all-threats score exactly 0.0 for each forest pixel. The source is experimental and needs visual validation before a release.

## Hydrography source candidates

- HydroRIVERS v1 is a global vector river network. Its stated coverage includes rivers with catchments of at least 10 km² or mean flow of at least 0.1 m³/s. It is free for commercial and non-commercial use under the HydroSHEDS license. Review and include the official license and attribution before distribution: https://www.hydrosheds.org/products/hydrorivers
- HydroLAKES v1 provides global lake shoreline polygons for lakes of at least 10 ha. It is CC BY 4.0. It is not used by the current natural-only pipeline. Its `Lake_type=1` value is the default and can include unidentified small human-made reservoirs, so it cannot certify every included polygon as natural. See the official technical documentation: https://data.hydrosheds.org/file/technical-documentation/HydroLAKES_TechDoc_v10.pdf

HydroRIVERS v1 is the active river-line source in the global natural-world pipeline. It is always combined with the GLWD v2 mask. River lines are removed over reservoirs (03), uncertain permanent waterbodies (06), salt pans (32), and rice paddies (33). HydroLAKES is not used because its default lake type can include unidentified human-made reservoirs.


Official public tile access: `https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/`. The source is delivered as 2,651 3-by-3-degree Cloud-Optimized GeoTIFF tiles. The source collection is about 117 GB. The repository now includes `Tools/geodata/download_worldcover_tiles.py` to list the public bucket, select tiles by geographic bounding box, download with size checks, and write SHA-256 provenance metadata. See `Tools/geodata/README.md`.


The official global HydroRIVERS v1 Shapefile download is `https://data.hydrosheds.org/file/HydroRIVERS/HydroRIVERS_v10_shp.zip` (544 MB). The repository includes `Tools/geodata/download_hydrorivers.py` for verified download and safe extraction. The active workflow uses the indexed File Geodatabase below. The generator rasterizes tile-intersecting river reaches from zoom 4 by default.


The indexed global File Geodatabase archive is `https://data.hydrosheds.org/file/HydroRIVERS/HydroRIVERS_v10.gdb.zip` (about 618 MB). The repository includes `Tools/geodata/download_hydrorivers_gdb.py`. This is the preferred source format for tile-by-tile spatial filtering. The natural river data job produces a river-only tile manifest. It does not need WorldCover and does not create cities, roads, dams, or other human-made features.


## Global forest management mask

- Dataset: Global Forest Management Type Map at 100 m resolution for 2020.
- DOI: https://doi.org/10.5281/zenodo.20396072
- Source record: https://zenodo.org/records/20396072
- License: Creative Commons Attribution 4.0 International.
- Resolution: 100 m.
- Source status: experimental.
- Source file: `global_forest_management_2020_100m_v1.tif` (about 2.1 GB).
- The downloader verifies the file size and Zenodo MD5, then records a SHA-256 checksum.

Only class 11 is accepted as natural forest. It represents naturally regenerating forest without visible signs of management, including primary forest. Each accepted pixel must also have a GHM v3 all-threats score of exactly 0.0. Classes 20, 31, 32, 33, 40, 50, 53, and 100 are excluded. This prevents managed forest, plantations, rubber, oil palm, tree crops, agroforestry, and other trees from being rendered as natural forest. The dataset is experimental, so this layer must remain identified as such in the output manifest.

The full 2.1 GB source is not included in the Android package. It is used in the cloud pipeline to filter ESA WorldCover tree-cover pixels. Only the derived natural forest texture tiles are packaged.

## GLWD v2 natural water and wetland layer

The natural-world pipeline uses the GLWD v2 main-class grid at 15 arc-seconds (about 500 m at the equator), with coverage from 56° S to 84° N. It is licensed CC BY 4.0. The pipeline accepts natural freshwater lakes (class 01), saline lakes (02), large rivers (04), large estuarine rivers (05), and small streams (07). It accepts wetland classes 08-27 and 29-31, plus mangroves (28). It excludes reservoirs (03), uncertain other permanent waterbodies (06), salt pans (32) pending natural-only validation, and rice paddies (33). Antarctica is not covered by this source.

The downloader queries the public Figshare API for the combined-class GeoTIFF archive, verifies the archive and extracted main-class raster, and writes a source manifest. The generator converts the selected GLWD classes into natural water, wetland, and mangrove texture classes. The original source archive and raster are not included in the Android package. Only derived RGBA tiles and source provenance are packaged.

The cloud downloader uses the canonical Zenodo download endpoint, resumes interrupted transfers with HTTP Range requests, and verifies the published MD5 before writing the source manifest. The large source raster is never packaged with the Android build.

The current downloader selects the 100 m GeoTIFF from the Zenodo record metadata, uses the record's binary content endpoint, resumes interrupted HTTP Range transfers, and verifies the published MD5 before accepting the source.

HydroRIVERS line pixels are suppressed wherever the GLWD v2 grid identifies reservoirs (03), uncertain permanent waterbodies (06), salt pans (32), or rice paddies (33). This prevents river lines from restoring excluded human-made or uncertain water classes.

HydroRIVERS is filtered by Strahler stream order to match map scale: order 6 and above at zoom 4, order 5 and above at zoom 5, and order 4 and above at zoom 6. This reduces dense sub-pixel streams and keeps the global overlay readable.

## Köppen-Geiger climate classification

The natural-world generator accepts the 1991-2020 global Köppen-Geiger 1 km COG from the Stanford Natural Capital Alliance. It is CC BY 4.0 and is attributed to Beck et al. (2023), DOI 10.1038/s41597-023-02549-6. Climate classes 30 (ET) and 31 (EF) are used only with ESA WorldCover class 100 (moss/lichen) to identify tundra. Climate alone does not create tundra, snow, ice, or desert.

COG: https://data.naturalcapitalalliance.stanford.edu/download/global/koppen_geiger_climatezones/koppen_geiger_climatezones_1991_2020_1km.tif


### Köppen-Geiger climate classification

The natural-world build creates a provenance manifest for the 1991-2020 global Köppen-Geiger 1 km map. The generator reads the Stanford/NatCap Cloud-Optimized GeoTIFF through GDAL range requests. The source is licensed CC BY 4.0 and is attributed to Beck et al. (2023), DOI 10.1038/s41597-023-02549-6. Climate classes are used only to refine observed moss/lichen into polar tundra and observed bare ground into arid desert when the GHM v3 human-modification score is exactly zero. Climate alone does not create vegetation, snow, or landforms.
