#!/usr/bin/env python3
"""Download a bounded NOAA ETOPO 2022 subset and expose it as a GeoTIFF."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path


DATASET_URL = "https://oceanwatch.pifsc.noaa.gov/erddap/griddap/ETOPO_2022_v1_30s.nc"
DATASET_NAME = "ETOPO 2022 30 Arc-Second Global Relief Model"
RESOLUTION_ARC_SECONDS = 30
ATTRIBUTION = (
    "NOAA National Centers for Environmental Information (NCEI), "
    "ETOPO 2022 30 Arc-Second Global Relief Model, DOI: 10.25921/fd45-gt74"
)
SOURCE_LICENSE = "CC0 1.0 Universal"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download_subset(output: Path, west: float, south: float, east: float, north: float) -> Path:
    try:
        import numpy as np
        import rasterio
        from rasterio.crs import CRS
    except ImportError as exc:
        raise RuntimeError("Install Tools/geodata/requirements.txt first.") from exc

    if not (-180 <= west < east <= 180 and -85 <= south < north <= 85):
        raise ValueError("Invalid bounds. Require -180 <= west < east <= 180 and -85 <= south < north <= 85.")
    if west < 0:
        raise ValueError("This preview downloader currently accepts east-longitude bounds only (west >= 0).")

    output.mkdir(parents=True, exist_ok=True)
    netcdf_path = output / "etopo-region.nc"
    geotiff_path = output / "etopo-region.tif"
    query = f"z[({south}):1:({north})][({west}):1:({east})]"
    url = DATASET_URL + "?" + urllib.parse.quote(query, safe="z[]():.-")
    last_error = None

    for attempt in range(3):
        temporary = netcdf_path.with_suffix(".nc.part")
        try:
            request = urllib.request.Request(
                url,
                headers={"User-Agent": "REGNARIS-regional-preview/1.0"},
            )
            digest = hashlib.sha256()
            with urllib.request.urlopen(request, timeout=240) as response, temporary.open("wb") as stream:
                expected = response.headers.get("Content-Length")
                total = 0
                while True:
                    chunk = response.read(1024 * 1024)
                    if not chunk:
                        break
                    stream.write(chunk)
                    digest.update(chunk)
                    total += len(chunk)
                    if total and total % (32 * 1024 * 1024) < len(chunk):
                        print(f"NOAA subset downloaded: {total:,} bytes", flush=True)
                if expected and total != int(expected):
                    raise RuntimeError(f"Incomplete NOAA subset: {total} of {expected} bytes.")
            if temporary.stat().st_size < 1024 * 1024:
                raise RuntimeError("NOAA returned an unexpectedly small NetCDF subset.")
            temporary.replace(netcdf_path)
            last_error = None
            break
        except Exception as exc:
            last_error = exc
            temporary.unlink(missing_ok=True)
            if attempt < 2:
                time.sleep(4 * (attempt + 1))

    if last_error is not None:
        raise RuntimeError(f"Could not download NOAA ETOPO subset: {last_error}") from last_error

    subdataset = f'NETCDF:"{netcdf_path}":z'
    with rasterio.open(subdataset) as source:
        if source.count != 1 or source.width < 100 or source.height < 100:
            raise RuntimeError(
                f"Unexpected ETOPO subset dimensions: {source.width}x{source.height}, bands={source.count}"
            )
        transform = source.transform
        if transform.a <= 0 or transform.e >= 0:
            raise RuntimeError(f"Unexpected NetCDF raster orientation: {transform}")
        values = source.read(1, masked=True).astype("float32").filled(np.nan)
        profile = {
            "driver": "GTiff",
            "width": source.width,
            "height": source.height,
            "count": 1,
            "dtype": "float32",
            "crs": source.crs or CRS.from_epsg(4326),
            "transform": transform,
            "nodata": float("nan"),
            "compress": "deflate",
            "predictor": 3,
            "tiled": True,
        }
        with rasterio.open(geotiff_path, "w", **profile) as target:
            target.write(values, 1)
            target.update_tags(
                VERTICAL_DATUM="EGM2008",
                SOURCE=f"NOAA {DATASET_NAME}",
                LICENSE=SOURCE_LICENSE,
            )

    with rasterio.open(geotiff_path) as check:
        if check.crs is None or check.width != source.width or check.height != source.height:
            raise RuntimeError("Converted regional GeoTIFF failed its structural check.")

    manifest = {
        "dataset": DATASET_NAME,
        "datasetType": "DTM",
        "coverage": [west, south, east, north],
        "resolutionArcSeconds": RESOLUTION_ARC_SECONDS,
        "coordinateReferenceSystem": "EPSG:4326",
        "verticalDatum": "EGM2008",
        "sourceUrl": DATASET_URL,
        "sourceQuery": query,
        "sourceAttribution": ATTRIBUTION,
        "sourceLicense": SOURCE_LICENSE,
        "doi": "10.25921/fd45-gt74",
        "netcdfSha256": sha256_file(netcdf_path),
        "geotiffSha256": sha256_file(geotiff_path),
        "file": geotiff_path.name,
    }
    (output / "etopo-region-source-manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n",
        encoding="utf-8",
    )
    print(
        f"Regional ETOPO ready: {geotiff_path} "
        f"({check.width}x{check.height}, {geotiff_path.stat().st_size:,} bytes)",
        flush=True,
    )
    return geotiff_path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bbox", nargs=4, type=float, required=True, metavar=("WEST", "SOUTH", "EAST", "NORTH"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        download_subset(args.output, *args.bbox)
    except Exception as exc:
        print(f"Regional ETOPO download failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
