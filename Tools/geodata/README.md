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

## Generate terrain tiles

Install dependencies:

```bash
python -m pip install -r Tools/geodata/requirements.txt
```

Generate a bounded tile pyramid from a source elevation GeoTIFF:

```bash
python Tools/geodata/generate_tiles.py \
  --input /path/to/source-dem.tif \
  --output /path/to/regnaris-terrain \
  --vertical-datum "EGM2008" \
  --zoom-min 0 \
  --zoom-max 4
```

The source raster must have a correct CRS. The vertical datum label must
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
python Tools/geodata/validate_manifest.py /path/to/regnaris-terrain/world-terrain.json
```

Core coordinate helpers and tests use only the Python standard library.
The raster tiler requires rasterio and NumPy.
