#!/usr/bin/env python3
"""Download the global NOAA ETOPO 2022 60-arc-second elevation GeoTIFF."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
import urllib.request
from pathlib import Path

SOURCE_URL = (
    "https://www.ngdc.noaa.gov/mgg/global/relief/ETOPO2022/data/60s/"
    "60s_surface_elev_gtif/ETOPO_2022_v1_60s_N90W180_surface.tif"
)
FILENAME = "ETOPO_2022_v1_60s_N90W180_surface.tif"
ATTRIBUTION = (
    "NOAA National Centers for Environmental Information (NCEI), "
    "ETOPO 2022 60 Arc-Second Global Relief Model, DOI: 10.25921/fd45-gt74"
)
LICENSE = "CC0 1.0 Universal"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_geotiff(path: Path) -> dict:
    try:
        import rasterio
    except ImportError as exc:
        raise RuntimeError(
            "Missing rasterio. Install Tools/geodata/requirements.txt."
        ) from exc

    with rasterio.open(path) as dataset:
        if dataset.count < 1:
            raise ValueError("ETOPO source has no elevation band.")
        if dataset.crs is None:
            raise ValueError("ETOPO source has no coordinate reference system.")
        source_wkt = dataset.crs.to_wkt().upper()
        is_wgs84 = (
            dataset.crs.to_epsg() == 4326
            or "WGS 84" in source_wkt
            or "WGS_1984" in source_wkt
            or "WGS84" in source_wkt
        )
        if not is_wgs84:
            raise ValueError(
                "ETOPO source must use WGS 84 geographic coordinates. "
                f"Found: {dataset.crs}"
            )
        if "EGM2008" not in source_wkt:
            raise ValueError(
                "ETOPO source CRS must declare the EGM2008 vertical datum. "
                f"Found: {dataset.crs}"
            )
        bounds = dataset.bounds
        if (
            bounds.left > -179.9
            or bounds.bottom > -89.9
            or bounds.right < 179.9
            or bounds.top < 89.9
        ):
            raise ValueError("ETOPO source does not cover the full world.")
        if dataset.width < 20000 or dataset.height < 10000:
            raise ValueError("ETOPO source dimensions are below global 60s expectations.")
        return {
            "width": dataset.width,
            "height": dataset.height,
            "bounds": [bounds.left, bounds.bottom, bounds.right, bounds.top],
            "crs": dataset.crs.to_string(),
            "nodata": dataset.nodata,
            "dtype": dataset.dtypes[0],
        }


def download_source(output_dir: Path, overwrite: bool = False) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    destination = output_dir / FILENAME

    if destination.exists() and not overwrite:
        raster_info = validate_geotiff(destination)
        digest = sha256_file(destination)
    else:
        temporary = destination.with_suffix(destination.suffix + ".part")
        last_error = None
        for attempt in range(3):
            try:
                request = urllib.request.Request(
                    SOURCE_URL,
                    headers={"User-Agent": "REGNARIS-geodata-builder/1.0"},
                )
                digest = hashlib.sha256()
                with urllib.request.urlopen(request, timeout=180) as response:
                    status = getattr(response, "status", 200)
                    if status != 200:
                        raise RuntimeError(f"ETOPO server returned HTTP {status}.")
                    content_length = response.headers.get("Content-Length")
                    expected_bytes = int(content_length) if content_length else None
                    print(
                        "Downloading global ETOPO 60s source: "
                        + (f"{expected_bytes:,} bytes" if expected_bytes else "size unknown"),
                        flush=True,
                    )
                    downloaded_bytes = 0
                    next_report = 64 * 1024 * 1024
                    with temporary.open("wb") as stream:
                        while True:
                            chunk = response.read(1024 * 1024)
                            if not chunk:
                                break
                            stream.write(chunk)
                            digest.update(chunk)
                            downloaded_bytes += len(chunk)
                            if downloaded_bytes >= next_report:
                                print(
                                    f"ETOPO download: {downloaded_bytes:,} bytes",
                                    flush=True,
                                )
                                next_report += 64 * 1024 * 1024
                        stream.flush()

                    if expected_bytes is not None and downloaded_bytes != expected_bytes:
                        raise RuntimeError(
                            f"Incomplete ETOPO download: {downloaded_bytes} of {expected_bytes} bytes."
                        )
                    print(f"ETOPO source downloaded: {downloaded_bytes:,} bytes", flush=True)

                if temporary.stat().st_size < 100 * 1024 * 1024:
                    raise RuntimeError("ETOPO download is unexpectedly small.")

                raster_info = validate_geotiff(temporary)
                temporary.replace(destination)
                digest = digest.hexdigest()
                last_error = None
                break
            except Exception as exc:
                last_error = exc
                if temporary.exists():
                    temporary.unlink()
                if attempt < 2:
                    time.sleep(3 * (attempt + 1))

        if last_error is not None:
            raise RuntimeError(f"Could not acquire a valid ETOPO source: {last_error}") from last_error

    manifest = {
        "dataset": "ETOPO 2022 60 Arc-Second Global Relief Model",
        "datasetType": "DTM",
        "coverage": "global",
        "resolutionArcSeconds": 60,
        "coordinateReferenceSystem": "EPSG:4326",
        "verticalDatum": "EGM2008",
        "contains": ["land topography", "ocean bathymetry"],
        "sourceUrl": SOURCE_URL,
        "sourceAttribution": ATTRIBUTION,
        "sourceLicense": LICENSE,
        "doi": "10.25921/fd45-gt74",
        "sha256": digest,
        "file": destination.name,
        "raster": raster_info,
    }
    manifest_path = output_dir / "etopo-source-manifest.json"
    temporary_manifest = manifest_path.with_suffix(".json.tmp")
    temporary_manifest.write_text(
        json.dumps(manifest, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary_manifest.replace(manifest_path)
    return destination


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, help="Directory for the global source GeoTIFF")
    parser.add_argument("--overwrite", action="store_true")
    return parser.parse_args()


def main() -> int:
    try:
        args = parse_args()
        source = download_source(Path(args.output), args.overwrite)
    except Exception as exc:
        print(f"ETOPO download failed: {exc}", file=sys.stderr)
        return 1
    print(f"Global ETOPO source ready: {source}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
