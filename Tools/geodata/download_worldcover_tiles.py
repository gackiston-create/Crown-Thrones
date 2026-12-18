#!/usr/bin/env python3
"""Download selected ESA WorldCover 2021 v200 COG tiles from the public S3 bucket."""

from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

BUCKET = "https://esa-worldcover.s3.eu-central-1.amazonaws.com"
PREFIX = "v200/2021/map/"
TILE_PATTERN = re.compile(r"_(N|S)(\d{2})(E|W)(\d{3})_Map\.tif$", re.IGNORECASE)
ATTRIBUTION = (
    "© ESA WorldCover project 2021 / Contains modified Copernicus "
    "Sentinel data (2021) processed by ESA WorldCover consortium"
)


def parse_tile_bounds(filename: str) -> tuple[float, float, float, float] | None:
    match = TILE_PATTERN.search(filename)
    if not match:
        return None
    lat_sign, lat_value, lon_sign, lon_value = match.groups()
    latitude = float(lat_value) * (1 if lat_sign.upper() == "N" else -1)
    longitude = float(lon_value) * (1 if lon_sign.upper() == "E" else -1)
    return longitude, latitude, longitude + 3.0, latitude + 3.0


def intersects_bbox(
    tile_bounds: tuple[float, float, float, float],
    bbox: tuple[float, float, float, float] | None,
) -> bool:
    if bbox is None:
        return True
    west, south, east, north = bbox
    left, bottom, right, top = tile_bounds
    if top < south or bottom > north:
        return False
    if west <= east:
        return not (right < west or left > east)
    return not (right < west and left > east)


def list_worldcover_keys() -> list[dict[str, object]]:
    keys: list[dict[str, object]] = []
    token: str | None = None
    while True:
        params = {"list-type": "2", "prefix": PREFIX}
        if token:
            params["continuation-token"] = token
        url = BUCKET + "/?" + urllib.parse.urlencode(params)
        request = urllib.request.Request(url, headers={"User-Agent": "REGNARIS-geodata/1.0"})
        with urllib.request.urlopen(request, timeout=90) as response:
            root = ET.fromstring(response.read())

        namespace = {"s3": "http://s3.amazonaws.com/doc/2006-03-01/"}
        for item in root.findall("s3:Contents", namespace):
            key = item.findtext("s3:Key", default="", namespaces=namespace)
            if key.endswith("_Map.tif"):
                size = int(item.findtext("s3:Size", default="0", namespaces=namespace))
                etag = item.findtext("s3:ETag", default="", namespaces=namespace).strip('"')
                keys.append({"key": key, "size": size, "etag": etag})

        truncated = root.findtext("s3:IsTruncated", default="false", namespaces=namespace)
        if truncated.lower() != "true":
            break
        token = root.findtext(
            "s3:NextContinuationToken", default="", namespaces=namespace
        )
        if not token:
            raise RuntimeError("S3 listing is truncated but has no continuation token")
    unique = {str(item["key"]): item for item in keys}
    return [unique[key] for key in sorted(unique)]


def download_one(key: str, output: Path) -> dict[str, object]:
    filename = Path(key).name
    destination = output / filename
    url = BUCKET + "/" + urllib.parse.quote(key, safe="/")
    request = urllib.request.Request(
        url,
        method="HEAD",
        headers={"User-Agent": "REGNARIS-geodata/1.0"},
    )
    with urllib.request.urlopen(request, timeout=90) as response:
        expected_size = int(response.headers.get("Content-Length", "0"))
        etag = response.headers.get("ETag", "").strip('"')

    if expected_size <= 0:
        raise RuntimeError(f"source has no valid Content-Length: {key}")

    if destination.is_file() and destination.stat().st_size == expected_size:
        return {
            "key": key,
            "path": filename,
            "size": expected_size,
            "sha256": sha256_file(destination),
            "etag": etag,
            "status": "reused",
        }

    temporary = destination.with_suffix(destination.suffix + ".part")
    digest = hashlib.sha256()
    received = 0
    get_request = urllib.request.Request(
        url,
        headers={"User-Agent": "REGNARIS-geodata/1.0"},
    )
    try:
        with urllib.request.urlopen(get_request, timeout=180) as response:
            with temporary.open("wb") as stream:
                while True:
                    chunk = response.read(4 * 1024 * 1024)
                    if not chunk:
                        break
                    stream.write(chunk)
                    digest.update(chunk)
                    received += len(chunk)
        if received != expected_size:
            raise IOError(
                f"short download for {key}: received {received}, expected {expected_size}"
            )
        temporary.replace(destination)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise

    return {
        "key": key,
        "path": filename,
        "size": received,
        "sha256": digest.hexdigest(),
        "etag": etag,
        "status": "downloaded",
    }


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build(args: argparse.Namespace) -> Path:
    if args.workers < 1 or args.workers > 16:
        raise ValueError("workers must be between 1 and 16")
    if args.max_tiles < 1:
        raise ValueError("max-tiles must be positive")

    bbox = tuple(args.bbox) if args.bbox else None
    if bbox is not None:
        west, south, east, north = bbox
        if not all(map(lambda value: value == value and abs(value) != float("inf"), bbox)):
            raise ValueError("bbox values must be finite")
        if not (-180 <= west <= 180 and -180 <= east <= 180):
            raise ValueError("bbox longitude values must be in [-180, 180]")
        if not (-90 <= south < north <= 90):
            raise ValueError("bbox latitude values must satisfy -90 <= south < north <= 90")

    keys = list_worldcover_keys()
    selected = []
    for item in keys:
        key = str(item["key"])
        bounds = parse_tile_bounds(Path(key).name)
        if bounds is not None and intersects_bbox(bounds, bbox):
            selected.append(item)

    if not selected:
        raise RuntimeError("No WorldCover tiles intersect the requested area")
    if len(selected) > args.max_tiles:
        raise ValueError(
            f"selected {len(selected)} WorldCover tiles, above --max-tiles={args.max_tiles}"
        )

    output = Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    records: list[dict[str, object]] = []
    failures: list[str] = []

    if args.remote_only:
        for item in selected:
            key = str(item["key"])
            url = BUCKET + "/" + urllib.parse.quote(key, safe="/")
            records.append({
                "key": key,
                "path": Path(key).name,
                "url": url,
                "size": int(item["size"]),
                "etag": item["etag"],
                "status": "remote",
            })
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as executor:
            futures = {
                executor.submit(download_one, str(item["key"]), output): str(item["key"])
                for item in selected
            }
            for future in concurrent.futures.as_completed(futures):
                key = futures[future]
                try:
                    record = future.result()
                    records.append(record)
                    print(
                        f"{record['status']}: {record['path']} "
                        f"({record['size']} bytes)"
                    )
                except Exception as exc:
                    failures.append(f"{key}: {exc}")

        if failures:
            raise RuntimeError(
                "WorldCover downloads failed:\n" + "\n".join(failures)
            )

    records.sort(key=lambda item: str(item["path"]))
    manifest = {
        "schemaVersion": 1,
        "datasetId": "esa-worldcover-2021-v200",
        "sourceDataset": "ESA WorldCover 2021 v200",
        "sourceYear": 2021,
        "sourceDoi": "10.5281/zenodo.7254221",
        "sourceLicense": "CC BY 4.0",
        "sourceAttribution": ATTRIBUTION,
        "sourceUrl": BUCKET + "/" + PREFIX,
        "coordinateReferenceSystem": "EPSG:4326",
        "tileSizeDegrees": 3,
        "requestedBbox": list(bbox) if bbox else None,
        "tiles": records,
    }
    manifest_path = output / "worldcover-source-manifest.json"
    temporary = output / "worldcover-source-manifest.json.tmp"
    temporary.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    temporary.replace(manifest_path)
    action = "Indexed remote" if args.remote_only else "Downloaded"
    print(f"{action} {len(records)} WorldCover tiles: {manifest_path}")
    return manifest_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    parser.add_argument(
        "--bbox",
        nargs=4,
        type=float,
        metavar=("WEST", "SOUTH", "EAST", "NORTH"),
        help="Optional geographic bounding box. West may exceed east at the antimeridian.",
    )
    parser.add_argument("--max-tiles", type=int, default=3000)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--remote-only", action="store_true",
                        help="Write a remote COG manifest without downloading the source tiles")
    return parser.parse_args()


def main() -> int:
    try:
        manifest = build(parse_args())
    except Exception as exc:
        print(f"WorldCover download failed: {exc}", file=sys.stderr)
        return 1
    print(f"WorldCover source preparation complete: {manifest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
