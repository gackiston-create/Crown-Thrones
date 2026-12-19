#!/usr/bin/env python3
"""Download a bounded NOAA ETOPO 2022 15-arc-second subset as a GeoTIFF."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
import rasterio
from rasterio.crs import CRS
from rasterio.enums import Resampling
from rasterio.transform import from_origin
from rasterio.vrt import WarpedVRT
from rasterio.windows import Window


DATASET_URL = "https://oceanwatch.pifsc.noaa.gov/erddap/griddap/ETOPO_2022_v1_15s.nc"
DATASET_NAME = "ETOPO 2022 15 Arc-Second Global Relief Model"
RESOLUTION_ARC_SECONDS = 15
ATTRIBUTION = (
    "NOAA National Centers for Environmental Information (NCEI), "
    "ETOPO 2022 15 Arc-Second Global Relief Model, DOI: 10.25921/fd45-gt74"
)
SOURCE_LICENSE = "CC0 1.0 Universal"

GRID_STEP = RESOLUTION_ARC_SECONDS / 3600.0
GRID_LAT_ORIGIN = -89.99791666666667
GRID_LON_ORIGIN = 0.0020833333333333333
MAX_ROWS_PER_CHUNK = 1024
DOWNLOAD_ATTEMPTS = 3
DOWNLOAD_TIMEOUT_SECONDS = 240


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _grid_start_index(value: float, origin: float) -> int:
    return math.ceil(((value - origin) / GRID_STEP) - 1e-9)


def _grid_stop_index(value: float, origin: float) -> int:
    return math.floor(((value - origin) / GRID_STEP) + 1e-9)


def latitude_chunk_ranges(
    south: float,
    north: float,
    max_rows: int = MAX_ROWS_PER_CHUNK,
) -> list[tuple[int, int, float, float]]:
    """Return non-overlapping inclusive ETOPO grid-row chunks, south to north."""
    if max_rows < 2:
        raise ValueError("max_rows must be at least 2")
    first = _grid_start_index(south, GRID_LAT_ORIGIN)
    last = _grid_stop_index(north, GRID_LAT_ORIGIN)
    if last - first < 1:
        raise ValueError("Requested latitude range contains fewer than two ETOPO rows")

    chunks = []
    for row_start in range(first, last + 1, max_rows):
        row_stop = min(row_start + max_rows - 1, last)
        chunks.append((
            row_start,
            row_stop,
            GRID_LAT_ORIGIN + row_start * GRID_STEP,
            GRID_LAT_ORIGIN + row_stop * GRID_STEP,
        ))
    return chunks


def _download_chunk(url: str, destination: Path) -> str:
    last_error: Exception | None = None
    for attempt in range(DOWNLOAD_ATTEMPTS):
        temporary = destination.with_suffix(destination.suffix + ".part")
        try:
            request = urllib.request.Request(
                url,
                headers={"User-Agent": "REGNARIS-regional-preview/1.0"},
            )
            digest = hashlib.sha256()
            total = 0
            with urllib.request.urlopen(
                request, timeout=DOWNLOAD_TIMEOUT_SECONDS
            ) as response, temporary.open("wb") as stream:
                expected = response.headers.get("Content-Length")
                while True:
                    chunk = response.read(1024 * 1024)
                    if not chunk:
                        break
                    stream.write(chunk)
                    digest.update(chunk)
                    total += len(chunk)
                    if total and total % (16 * 1024 * 1024) < len(chunk):
                        print(
                            f"NOAA ETOPO chunk {destination.name}: "
                            f"{total:,} bytes downloaded",
                            flush=True,
                        )
                if expected and total != int(expected):
                    raise RuntimeError(
                        f"Incomplete ETOPO chunk: {total} of {expected} bytes"
                    )
            if total < 1024 * 1024:
                raise RuntimeError(
                    f"ETOPO chunk is unexpectedly small ({total:,} bytes)"
                )
            temporary.replace(destination)
            return digest.hexdigest()
        except Exception as exc:
            last_error = exc
            temporary.unlink(missing_ok=True)
            if attempt + 1 < DOWNLOAD_ATTEMPTS:
                delay = 5 * (attempt + 1)
                print(
                    f"ETOPO chunk attempt {attempt + 1} failed: {exc}; "
                    f"retrying in {delay}s",
                    flush=True,
                )
                time.sleep(delay)

    raise RuntimeError(
        f"Could not download ETOPO chunk {destination.name}: {last_error}"
    ) from last_error


def download_subset(
    output: Path,
    west: float,
    south: float,
    east: float,
    north: float,
) -> Path:
    if not (-180 <= west < east <= 180 and -85 <= south < north <= 85):
        raise ValueError(
            "Invalid bounds. Require -180 <= west < east <= 180 and -85 <= south < north <= 85."
        )
    if west < 0:
        raise ValueError(
            "This preview downloader currently accepts east-longitude bounds only (west >= 0)."
        )

    output.mkdir(parents=True, exist_ok=True)
    geotiff_path = output / "etopo-region.tif"

    lon_first = _grid_start_index(west, GRID_LON_ORIGIN)
    lon_last = _grid_stop_index(east, GRID_LON_ORIGIN)
    if lon_last - lon_first < 1:
        raise ValueError("Requested longitude range contains fewer than two ETOPO columns")
    aligned_west = GRID_LON_ORIGIN + lon_first * GRID_STEP
    aligned_east = GRID_LON_ORIGIN + lon_last * GRID_STEP

    chunks = latitude_chunk_ranges(south, north)
    chunk_records = []
    for index, (row_start, row_stop, chunk_south, chunk_north) in enumerate(chunks):
        query = (
            f"z[({chunk_south:.12f}):1:({chunk_north:.12f})]"
            f"[({aligned_west:.12f}):1:({aligned_east:.12f})]"
        )
        url = DATASET_URL + "?" + urllib.parse.quote(
            query, safe="z[]():.-"
        )
        chunk_path = output / f"etopo-region-lat-{index:02d}.nc"
        print(
            f"Downloading ETOPO 15s chunk {index + 1}/{len(chunks)}: "
            f"{chunk_south:.6f} to {chunk_north:.6f} latitude",
            flush=True,
        )
        checksum = _download_chunk(url, chunk_path)
        chunk_records.append({
            "rowStart": row_start,
            "rowStop": row_stop,
            "south": chunk_south,
            "north": chunk_north,
            "query": query,
            "path": chunk_path,
            "sha256": checksum,
        })

    lat_first = chunks[0][0]
    lat_last = chunks[-1][1]
    width = lon_last - lon_first + 1
    total_height = lat_last - lat_first + 1
    aligned_south = GRID_LAT_ORIGIN + lat_first * GRID_STEP
    aligned_north = GRID_LAT_ORIGIN + lat_last * GRID_STEP
    target_transform = from_origin(
        aligned_west - (GRID_STEP * 0.5),
        aligned_north + (GRID_STEP * 0.5),
        GRID_STEP,
        GRID_STEP,
    )
    target_crs = CRS.from_epsg(4326)

    with rasterio.open(
        geotiff_path,
        "w",
        driver="GTiff",
        width=width,
        height=total_height,
        count=1,
        dtype="float32",
        crs=target_crs,
        transform=target_transform,
        nodata=float("nan"),
        compress="deflate",
        predictor=3,
        tiled=True,
    ) as target:
        for record in sorted(
            chunk_records, key=lambda item: item["rowStop"], reverse=True
        ):
            subdataset = f'NETCDF:"{record["path"]}":z'
            row_offset = lat_last - record["rowStop"]
            chunk_height = record["rowStop"] - record["rowStart"] + 1
            window = Window(0, row_offset, width, chunk_height)

            with rasterio.open(subdataset) as source:
                if source.count != 1 or source.width != width or source.height != chunk_height:
                    raise RuntimeError(
                        f"Unexpected ETOPO chunk dimensions in {record['path'].name}: "
                        f"{source.width}x{source.height}, expected {width}x{chunk_height}"
                    )

                # ERDDAP's final partial latitude slice can omit a usable
                # affine transform even though its selected grid indices are
                # exact. Reconstruct the source transform from the queried
                # 15-second XYZ grid rather than trusting incomplete metadata.
                source_transform = from_origin(
                    aligned_west - (GRID_STEP * 0.5),
                    record["north"] + (GRID_STEP * 0.5),
                    GRID_STEP,
                    GRID_STEP,
                )
                vrt_options = {
                    "src_crs": source.crs or target_crs,
                    "src_transform": source_transform,
                    "crs": target_crs,
                    "transform": target_transform,
                    "width": width,
                    "height": total_height,
                    "resampling": Resampling.bilinear,
                    "nodata": np.nan,
                }
                if source.nodata is not None:
                    vrt_options["src_nodata"] = source.nodata

                with WarpedVRT(source, **vrt_options) as aligned:
                    values = aligned.read(1, window=window, masked=True)
                    values = values.astype("float32").filled(np.nan)

                if values.shape != (chunk_height, width):
                    raise RuntimeError(
                        f"ETOPO chunk mosaic shape mismatch in {record['path'].name}: "
                        f"{values.shape}, expected {(chunk_height, width)}"
                    )
                if not np.isfinite(values).any():
                    raise RuntimeError(
                        f"ETOPO chunk produced no valid elevation samples: {record['path'].name}"
                    )

                target.write(values, 1, window=window)
                print(
                    f"Mosaicked {record['path'].name}: "
                    f"rows {row_offset}-{row_offset + chunk_height - 1}",
                    flush=True,
                )

        target.update_tags(
            VERTICAL_DATUM="EGM2008",
            SOURCE=f"NOAA {DATASET_NAME}",
            LICENSE=SOURCE_LICENSE,
        )

    aggregate_digest = hashlib.sha256()
    for record in sorted(chunk_records, key=lambda item: item["rowStart"]):
        aggregate_digest.update(record["sha256"].encode("ascii"))

    with rasterio.open(geotiff_path) as check:
        if (
            check.crs is None
            or check.count != 1
            or check.width != width
            or check.height != total_height
            or check.transform.e >= 0
        ):
            raise RuntimeError("Converted regional GeoTIFF failed its structural check")
        geotiff_width = check.width
        geotiff_height = check.height

    manifest = {
        "dataset": DATASET_NAME,
        "datasetType": "DTM",
        "coverage": [west, south, east, north],
        "alignedCoverage": [
            aligned_west,
            aligned_south,
            aligned_east,
            aligned_north,
        ],
        "resolutionArcSeconds": RESOLUTION_ARC_SECONDS,
        "coordinateReferenceSystem": "EPSG:4326",
        "verticalDatum": "EGM2008",
        "sourceUrl": DATASET_URL,
        "sourceQuery": (
            f"z[({aligned_south:.12f}):1:({aligned_north:.12f})]"
            f"[({aligned_west:.12f}):1:({aligned_east:.12f})]"
        ),
        "sourceQueries": [record["query"] for record in chunk_records],
        "sourceChunkCount": len(chunk_records),
        "sourceChunkSha256": [record["sha256"] for record in chunk_records],
        "netcdfSha256": aggregate_digest.hexdigest(),
        "geotiffSha256": sha256_file(geotiff_path),
        "sourceAttribution": ATTRIBUTION,
        "sourceLicense": SOURCE_LICENSE,
        "doi": "10.25921/fd45-gt74",
        "file": geotiff_path.name,
    }
    (output / "etopo-region-source-manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n",
        encoding="utf-8",
    )

    for record in chunk_records:
        record["path"].unlink(missing_ok=True)

    print(
        f"Regional ETOPO ready: {geotiff_path} "
        f"({geotiff_width}x{geotiff_height}, {geotiff_path.stat().st_size:,} bytes, "
        f"{len(chunk_records)} source chunks)",
        flush=True,
    )
    return geotiff_path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--bbox",
        nargs=4,
        type=float,
        required=True,
        metavar=("WEST", "SOUTH", "EAST", "NORTH"),
    )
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
