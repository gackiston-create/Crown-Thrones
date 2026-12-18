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
