#!/usr/bin/env python3
"""Download Copernicus GLO-30 Public or GLO-90 tiles for a geographic area."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

import boto3
from botocore import UNSIGNED
from botocore.config import Config

TILE_PATTERN = re.compile(
    r"^Copernicus_DSM_COG_(?P<resolution>10|30)_"
    r"(?P<lat_hemi>[NS])(?P<lat>\\d{2})_00_"
    r"(?P<lon_hemi>[EW])(?P<lon>\\d{3})_00_DEM$"
)
ATTRIBUTION = (
    "© DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 "
    "provided under COPERNICUS by the European Union and ESA; all rights reserved"
)


def parse_tile_bounds(folder: str) -> tuple[float, float, float, float] | None:
    """Return west, south, east, north for a Copernicus one-degree tile folder."""
    match = TILE_PATTERN.fullmatch(folder)
    if match is None:
        return None

    latitude = int(match.group("lat"))
    longitude = int(match.group("lon"))
    south = latitude if match.group("lat_hemi") == "N" else -latitude - 1
    west = longitude if match.group("lon_hemi") == "E" else -longitude - 1
    return float(west), float(south), float(west + 1), float(south + 1)


def intersects_bbox(
    tile_bounds: tuple[float, float, float, float],
    bbox: tuple[float, float, float, float],
) -> bool:
    west, south, east, north = tile_bounds
    request_west, request_south, request_east, request_north = bbox
    return (
        east > request_west
        and west < request_east
        and north > request_south
        and south < request_north
    )


def split_bbox(
    west: float, south: float, east: float, north: float
) -> list[tuple[float, float, float, float]]:
    if not (-180 <= west <= 180 and -180 <= east <= 180):
        raise ValueError("longitude must be within [-180, 180]")
    if not (-90 <= south < north <= 90):
        raise ValueError("latitude must satisfy -90 <= south < north <= 90")
    if west < east:
        return [(west, south, east, north)]
    if west > east:
        return [(west, south, 180.0, north), (-180.0, south, east, north)]
    raise ValueError("west and east longitude must not be equal")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download_tiles(args: argparse.Namespace) -> Path:
    resolution_code = "10" if args.resolution == 30 else "30"
    bucket = "copernicus-dem-30m" if args.resolution == 30 else "copernicus-dem-90m"
    bboxes = split_bbox(*args.bbox)

    client = boto3.client(
        "s3",
        region_name="eu-central-1",
        config=Config(signature_version=UNSIGNED, retries={"max_attempts": 8}),
    )

    response = client.get_object(Bucket=bucket, Key="tileList.txt")
    folders = response["Body"].read().decode("utf-8-sig").splitlines()

    selected: list[tuple[str, str]] = []
    for folder in folders:
        folder = folder.strip()
        if not folder:
            continue
        bounds = parse_tile_bounds(folder)
        if bounds is None:
            continue
        match = TILE_PATTERN.fullmatch(folder)
        if match is None or match.group("resolution") != resolution_code:
            continue
        if any(intersects_bbox(bounds, bbox) for bbox in bboxes):
            key = f"{folder}/{folder}.tif"
            selected.append((folder, key))

    selected.sort(key=lambda item: item[0])
    if len(selected) > args.max_tiles:
        raise ValueError(
            f"area needs {len(selected)} source tiles, above --max-tiles={args.max_tiles}"
        )
    if not selected:
        raise RuntimeError(
            "No public Copernicus DEM tiles intersect this area. "
            "The area may be ocean or outside the public GLO-30 coverage."
        )

    output = Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    records = []

    for index, (folder, key) in enumerate(selected, start=1):
        destination = output / f"{folder}.tif"
        if destination.exists() and not args.overwrite:
            print(f"[{index}/{len(selected)}] Reusing {destination.name}")
        else:
            temporary = destination.with_suffix(".tif.part")
            try:
                client.download_file(bucket, key, str(temporary))
                temporary.replace(destination)
            finally:
                if temporary.exists():
                    temporary.unlink()

        records.append({
            "tile": folder,
            "path": destination.name,
            "sha256": sha256_file(destination),
            "source": f"s3://{bucket}/{key}",
        })
        print(f"[{index}/{len(selected)}] Ready: {destination.name}")

    manifest = {
        "dataset": "Copernicus DEM GLO-30 Public" if args.resolution == 30
                   else "Copernicus DEM GLO-90",
        "bucket": bucket,
        "resolutionMetres": args.resolution,
        "verticalDatum": "EGM2008",
        "coordinateReferenceSystem": "EPSG:4326",
        "datasetType": "DSM",
        "bbox": args.bbox,
        "attribution": ATTRIBUTION,
        "tiles": records,
    }
    manifest_path = output / "copernicus-source-manifest.json"
    temporary_manifest = manifest_path.with_suffix(".json.tmp")
    temporary_manifest.write_text(
        json.dumps(manifest, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary_manifest.replace(manifest_path)
    return manifest_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--bbox",
        nargs=4,
        type=float,
        required=True,
        metavar=("WEST", "SOUTH", "EAST", "NORTH"),
        help="Geographic bounding box in degrees. west > east crosses the antimeridian.",
    )
    parser.add_argument("--resolution", type=int, choices=(30, 90), default=90)
    parser.add_argument("--output", required=True)
    parser.add_argument("--max-tiles", type=int, default=2500)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    if args.max_tiles < 1:
        parser.error("--max-tiles must be positive")
    try:
        split_bbox(*args.bbox)
    except ValueError as exc:
        parser.error(str(exc))
    return args


def main() -> int:
    try:
        manifest = download_tiles(parse_args())
    except Exception as exc:
        print(f"Copernicus tile download failed: {exc}", file=sys.stderr)
        return 1
    print(f"Copernicus source tiles ready. Manifest: {manifest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
