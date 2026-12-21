# Geospatial tools

## Runtime tile format

The data generator writes REGNARIS Height Tile (RGHT) files. Each file has a
32-byte little-endian header followed by row-major float32 elevation samples.
The header stores the version, compression flag, width, height, valid-sample minimum/maximum,
NaN NoData marker, and CRC32 of the uncompressed payload. The manifest stores a SHA-256 checksum
for the complete file.

Raster row zero is the north edge. The Unity mesh builder converts this to
south-to-north scene coordinates and preserves the same edge sample positions
between neighbouring tiles.

## Install dependencies

```bash
python -m pip install -r Tools/geodata/requirements.txt
```

## Download the global ETOPO source

The global base uses NOAA ETOPO 2022 at 60 arc-seconds. It includes land elevation
and ocean bathymetry. It uses EGM2008 and CC0 1.0. This source provides elevation and
bathymetry only. It does not provide forest, vegetation, snow-cover, wetland, or
natural-biome classification. Those layers require separate natural-environment datasets.

```bash
python Tools/geodata/download_etopo_global.py --output /tmp/etopo-source
```

Generate the global tile pyramid:

```bash
python Tools/geodata/generate_tiles.py \
  --input /tmp/etopo-source \
  --output /tmp/regnaris-world-data \
  --dataset-id regnaris-etopo2022-global \
  --dataset-type DTM \
  --vertical-datum EGM2008 \
  --source-attribution "NOAA NCEI ETOPO 2022 Global Relief Model" \
  --source-license "CC0 1.0 Universal" \
  --source-doi "10.25921/fd45-gt74" \
  --source-url "https://www.ncei.noaa.gov/products/etopo-global-relief-model" \
  --zoom-min 0 --zoom-max 6 --resolution 257 --max-tiles 6000
```

The global data build runs in GitHub Actions when a push commit message contains
`[data]` or `[build]`. It uploads `REGNARIS-world-terrain-data`. The Android
job places this artifact in `Assets/StreamingAssets/WorldData` before the Unity build.

## Download public Copernicus source tiles

The public AWS mirrors do not require AWS credentials. Download a bounded area first. The bounding box order is west, south, east, north, in degrees. A box can cross the antimeridian when west is greater than east.

```bash
python Tools/geodata/download_copernicus_tiles.py \
  --bbox 5 47 10 52 \
  --resolution 90 \
  --output /tmp/copernicus-source \
  --max-tiles 100
```

Use `--resolution 30` for the public GLO-30 bucket. GLO-30 has some unreleased country tiles. GLO-90 has wider coverage, but neither product is a bare-earth DTM. Both are DSM products and can include buildings and vegetation. Do not use them as terrain inputs for the natural-only world. The RGHT generator rejects a Copernicus source directory when its source manifest identifies the input as DSM. Do not relabel a DSM as DTM. A filtered product is acceptable only after a documented ground-filtering process and independent validation.

The downloader writes `copernicus-source-manifest.json` with source paths and SHA-256 hashes. Keep this file with the source archive.

## Generate terrain tiles

Generate a bounded tile pyramid from the downloaded source directory:

```bash
python Tools/geodata/generate_tiles.py \
  --input /path/to/source-dem.tif \
  --output /path/to/regnaris-terrain \
  --vertical-datum "EGM2008" \
  --zoom-min 0 \
  --zoom-max 4
```

The `--input` option can be repeated or can point to a directory of GeoTIFF files. The generator processes source files per output tile. It does not need a large intermediate mosaic. The source rasters must have a correct CRS. The vertical datum label must
describe the source data. Use --vertical-unit-scale 0.3048 for elevation
values in international feet. Do not use a unit multiplier to compensate
for an unknown vertical datum.

The generator:
- reprojects source elevation to EPSG:3857;
- creates XYZ tiles with 257 by 257 float32 samples by default (maximum runtime tile resolution is 513);
- places samples on tile edges so neighbour tiles share edge coordinates;
- stores runtime-ready DEFLATE-compressed RGHT tiles;
- preserves NoData values as NaN;
- writes CRC32 and SHA-256 checksums;
- writes a versioned manifest;
- refuses large jobs above --max-tiles unless the limit is raised.

Start with a small zoom range and a known test raster. Inspect tile edges,
vertical units, and NoData coverage before processing a global dataset.
Input datasets that cross the antimeridian must be split first.

## Validate a manifest

```bash
python Tools/geodata/validate_manifest.py /path/to/regnaris-terrain/world-terrain.json --verify-files
```

Core coordinate helpers and manifest structure checks use only the Python standard library. The raster tiler requires rasterio and NumPy. The `--verify-files` option checks every tile's SHA-256, RGHT header, DEFLATE payload, and CRC32.


## Generate natural land-cover tiles

The natural land-cover pipeline creates transparent RGBA PNG tiles that use the same Web Mercator XYZ grid as terrain. It uses nearest-neighbour resampling only. Unknown classes, cropland, built-up areas, and classes without independent natural-feature evidence remain transparent.

```bash
python Tools/geodata/generate_natural_tiles.py \
  --worldcover /path/to/esa-worldcover-tiles \
  --forest-management /path/to/forest-management-source-manifest.json \
  --glwd /path/to/glwd-source-manifest.json \
  --rivers /path/to/HydroRIVERS_v10.gdb \
  --naturalness /path/to/natural-shrub-grass-mask.tif \
  --hydrography /path/to/natural-hydrography-mask.tif \
  --snow-mask /path/to/snow-ice-observation-mask.tif \
  --output /path/to/regnaris-natural-data \
  --zoom-min 0 --zoom-max 6 --resolution 257
```

Vegetation, geology, and other evidence masks are optional. The output stays transparent for related classes when a mask is missing. GLWD v2 is mandatory when HydroRIVERS lines are used. HydroRIVERS vector lines are rasterized from zoom 4 by default. This avoids loading the full global river network into low-zoom tiles. The forest-management input uses only class 11 (unmanaged, naturally regenerating forest), and each accepted tree-cover pixel must also have a GHM v3 score of exactly 0.0. Do not use class 20 or plantation classes as natural forest.

Validate all output tiles:

```bash
python Tools/geodata/validate_natural_manifest.py \
  /path/to/regnaris-natural-data/natural-landcover.json --verify-files
```

The generator and validator are covered by the Python test suite. The Android workflow is wired to download `REGNARIS-natural-world-data` into `Assets/StreamingAssets/NaturalLandCover` before the Unity build. The first combined global artifact has not completed yet. The runtime loader also supports the matching persistent-data directory.


### Download ESA WorldCover source tiles

The official public AWS bucket provides the 2021 v200 10 m product as 2,651 Cloud-Optimized GeoTIFF tiles, each covering a 3 by 3 degree tile. Download only the tiles that cover the required area:

```bash
python Tools/geodata/download_worldcover_tiles.py \
  --bbox 5 47 10 52 \
  --output BuildData/WorldCover \
  --workers 4
```

The bounding box order is west, south, east, north. Omit `--bbox` to select all source tiles. The downloader lists the public S3 bucket, filters tile footprints, checks file sizes, downloads in parallel, computes SHA-256, and writes `worldcover-source-manifest.json`. The full collection is about 117 GB. Do not download the full collection to a small runner disk without a storage and processing plan.

Generate the natural land-cover pyramid from the downloaded directory with `generate_natural_tiles.py`. Source data attribution and CC BY 4.0 terms must remain in the derived manifest and distributed credits.


### Download and rasterize HydroRIVERS

Download the official global HydroRIVERS v1 Shapefile:

```bash
python Tools/geodata/download_hydrorivers.py \
  --output BuildData/HydroRIVERS
```

The downloader checks the archive size and SHA-256, tests the ZIP, extracts only the Shapefile components, rejects unsafe archive paths, and records source metadata.

Pass the extracted `.shp` file to `generate_natural_tiles.py` with `--rivers` and a GLWD v2 source manifest with `--glwd`. The generator rejects HydroRIVERS-only input without the GLWD exclusion mask. It rasterizes only tile-intersecting reaches, processes them in bounded batches, and starts at zoom 4 by default. HydroRIVERS is a mapped river network, not a complete inventory of small streams. Keep its official HydroSHEDS license and attribution with the game data.


### Build a global natural-world overlay

A river-only tile set does not need WorldCover input, but it requires GLWD v2 to suppress river lines over reservoirs and other excluded water classes:

```bash
python Tools/geodata/download_hydrorivers_gdb.py \
  --output BuildData/HydroRIVERS

python Tools/geodata/download_glwd.py --output BuildData/GLWD

python Tools/geodata/generate_natural_tiles.py \
  --glwd BuildData/GLWD/glwd-source-manifest.json \
  --rivers BuildData/HydroRIVERS/HydroRIVERS_v10.gdb \
  --river-min-zoom 4 \
  --worldcover-min-zoom 4 \
  --output BuildData/NaturalLandCover \
  --dataset-id regnaris-natural-world-v1 \
  --zoom-min 4 --zoom-max 6 --resolution 257 --max-tiles 6000

python Tools/geodata/validate_natural_manifest.py \
  BuildData/NaturalLandCover/natural-landcover.json --verify-files
```

The File Geodatabase is preferred over the Shapefile for repeated tile queries because it keeps its spatial index. The global natural-world job combines ESA WorldCover, the unmanaged-forest mask, GLWD v2, and HydroRIVERS. It uploads `REGNARIS-natural-world-data`. The Android build downloads the artifact into `Assets/StreamingAssets/NaturalLandCover`, where the runtime loader can read it.


For the full global source, use `--remote-only` instead of downloading all 117 GB:

```bash
python Tools/geodata/download_worldcover_tiles.py \
  --remote-only --output BuildData/WorldCover --max-tiles 3000

python Tools/geodata/generate_natural_tiles.py \
  --worldcover BuildData/WorldCover/worldcover-source-manifest.json \
  --glwd BuildData/GLWD/glwd-source-manifest.json \
  --rivers BuildData/HydroRIVERS/HydroRIVERS_v10.gdb \
  --river-min-zoom 4 \
  --output BuildData/NaturalLandCover \
  --zoom-min 0 --zoom-max 6 --resolution 257 --max-tiles 6000
```

Remote mode stores the public COG URLs, object sizes, and S3 ETags in the manifest. The generator builds lazy GDAL VRT mosaics and reads the COGs through HTTP range requests. It does not download the full WorldCover collection. Each derived tile is still written locally and receives its own SHA-256 checksum. To keep low-zoom processing bounded, zoom levels 0 through 3 use the verified GLWD water/wetland layer because their 257-pixel output cannot resolve the 10 m WorldCover source. At zoom 4 and above, the generator creates a tile-local VRT containing only the WorldCover COGs intersecting that tile; the global source index is parsed once and reused. This avoids sending all 2,651 remote COG references through every warp while preserving the source data needed at the output resolution.

## GLWD v2 natural water and wetland layer

The natural-world pipeline uses the GLWD v2 main-class grid at 15 arc-seconds (about 500 m at the equator), with coverage from 56° S to 84° N. It is licensed CC BY 4.0. The pipeline accepts natural freshwater lakes (class 01), saline lakes (02), large rivers (04), large estuarine rivers (05), and small streams (07). It accepts wetland classes 08-27 and 29-31, plus mangroves (28). It excludes reservoirs (03), uncertain other permanent waterbodies (06), salt pans (32) pending natural-only validation, and rice paddies (33). Antarctica is not covered by this source.

The downloader queries the public Figshare API for the combined-class GeoTIFF archive, verifies the archive and extracted main-class raster, and writes a source manifest. The generator converts the selected GLWD classes into natural water, wetland, and mangrove texture classes. The original source archive and raster are not included in the Android package. Only derived RGBA tiles and source provenance are packaged.

HydroRIVERS line pixels are suppressed wherever the GLWD v2 grid identifies reservoirs (03), uncertain permanent waterbodies (06), salt pans (32), or rice paddies (33). This prevents river lines from restoring excluded human-made or uncertain water classes.

HydroRIVERS is filtered by Strahler stream order to match map scale: order 6 and above at zoom 4, order 5 and above at zoom 5, and order 4 and above at zoom 6. This reduces dense sub-pixel streams and keeps the global overlay readable.

## Köppen-Geiger climate classification

The natural-world generator accepts the 1991-2020 global Köppen-Geiger 1 km COG from the Stanford Natural Capital Alliance. It is CC BY 4.0 and is attributed to Beck et al. (2023), DOI 10.1038/s41597-023-02549-6. Climate classes 30 (ET) and 31 (EF) are used only with ESA WorldCover class 100 (moss/lichen) to identify tundra. Climate alone does not create tundra, snow, ice, or desert.

COG: https://data.naturalcapitalalliance.stanford.edu/download/global/koppen_geiger_climatezones/koppen_geiger_climatezones_1991_2020_1km.tif


### Köppen-Geiger climate classification

The natural-world build creates a provenance manifest for the 1991-2020 global Köppen-Geiger 1 km map. The generator reads the Stanford/NatCap Cloud-Optimized GeoTIFF through GDAL range requests. The source is licensed CC BY 4.0 and is attributed to Beck et al. (2023), DOI 10.1038/s41597-023-02549-6. Climate classes are used only to refine observed moss/lichen into polar tundra and observed bare ground into arid desert when the GHM v3 human-modification score is exactly zero. Climate alone does not create vegetation, snow, or landforms.


## Global polygon land-water topology

The authoritative land/ocean and inland-water boundaries are derived from GSHHG 2.3.7 full-resolution closed polygons. The acquisition step extracts only the natural shoreline hierarchy (L1-L5; L5 selects the Antarctic ice-front and L6 is deliberately excluded as an alternative grounding line); political borders and other human-made layers are excluded.

Run the complete polygon pipeline:

```bash
python Tools/geodata/download_gshhg.py --output /tmp/gshhg
python Tools/geodata/generate_land_water_tiles.py \
  --source /tmp/gshhg \
  --output /tmp/regnaris-land-water \
  --zoom-min 0 --zoom-max 6 --resolution 257 --max-tiles 6000
python Tools/geodata/validate_land_water_manifest.py \
  /tmp/regnaris-land-water/land-water.json \
  --verify-files --require-global-coverage
```

The generated one-channel PNG masks use 0 for water and 1 for land. The L1-L5 polygon hierarchy is rasterized in order so lakes, islands-in-lakes, ponds, and the selected Antarctic ice-front preserve their intended classification. L6 grounding-line polygons are not mixed with L5. ETOPO remains the elevation/bathymetry source; polygons determine land/water topology. The Unity runtime streams the matching mask with each active terrain tile and uses it for the coastline classification shader input.

GSHHG is distributed under the GNU Lesser General Public License. Its source archive SHA-256, attribution, source URL, and layer hierarchy are preserved in gshhg-source-manifest.json. Review license and attribution requirements before redistributing modified source polygons.
