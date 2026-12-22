# REGNARIS third-party data register

## NOAA ETOPO 2022 Global Relief Model
- Version used by the current pipeline: 60 arc-second global ice-surface grid.
- Coverage: longitude -180..180, latitude -90..90; land elevation and ocean bathymetry.
- Horizontal CRS: WGS 84 (EPSG:4326); vertical datum: EGM2008.
- License: CC0 1.0 Universal.
- DOI: 10.25921/fd45-gt74.
- Official landing page: https://www.ncei.noaa.gov/products/etopo-global-relief-model
- REGNARIS changes: reprojected to EPSG:3857, resampled into XYZ tiles, encoded as RGHT v1 float32 with DEFLATE, CRC32 and SHA-256 metadata.
- Distribution: source and generated tile data are stored as workflow artifacts, not committed to Git. Attribution and DOI remain in manifests and credits.

## GSHHG shoreline hierarchy
- Version: GSHHG 2.3.7, full resolution.
- Dataset home: https://www.soest.hawaii.edu/pwessel/gshhg/
- Primary verified acquisition mirror: https://github.com/GenericMappingTools/gshhg-gmt/releases/tag/2.3.7 (release asset SHA-256: `8dbbe7e071e77e9e75f2d639239099ebca8d5c16d6a07df8169729d49f15cf41`). The retired NOAA download endpoint is not used.
- NOAA source information: https://www.ngdc.noaa.gov/mgg/shorelines/shorelines.html
- License: GNU Lesser General Public License (LGPL), as stated by NOAA NCEI. NOAA's landing page does not specify the LGPL version; preserve the exact license/readme distributed inside the source archive and record its version/hash when acquired.
- Attribution: Paul Wessel, SOEST, University of Hawai'i; Walter H. F. Smith, NOAA.
- REGNARIS selection: natural shoreline polygon hierarchy L1-L4 and Antarctic ice-front L5. L6 grounding line is not selected. No political boundaries, place labels, roads, settlements or human-made layers are imported.
- REGNARIS changes: geometries are validated/cleaned, reprojected and rasterized into binary XYZ PNG-L masks. Source archive SHA-256 and source metadata are stored beside the derived masks.
- Distribution: derived masks and provenance are workflow artifacts; the original archive and license text are retained in the artifact. No source or generated binary data is committed to Git.

## Existing natural-environment datasets
The following data sources are already documented in Assets/StreamingAssets/CREDITS.txt and remain governed by their original terms: ESA WorldCover (CC BY 4.0), Global Forest Management Type Map (CC BY 4.0), GLWD v2 (CC BY 4.0), HydroRIVERS/HydroSHEDS terms, GHM v3 (CC BY 4.0), and Köppen-Geiger (CC BY 4.0). Their existing pipelines are not regenerated as part of this Level 1 polygon import.