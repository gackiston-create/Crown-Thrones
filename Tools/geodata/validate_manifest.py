#!/usr/bin/env python3
"""Validate a REGNARIS terrain manifest without third-party dependencies."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path, PurePosixPath

MIN_TILE_RESOLUTION = 17
MAX_TILE_RESOLUTION = 513

REQUIRED_FIELDS = {
    "schemaVersion",
    "datasetId",
    "coordinateReferenceSystem",
    "tileScheme",
    "tileFormat",
    "payloadCompression",
    "elevationUnit",
    "verticalDatum",
    "sampleEncoding",
    "tileResolution",
    "availableZooms",
    "tiles",
}


def validate(manifest_path: Path) -> list[str]:
    errors: list[str] = []
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"cannot read manifest: {exc}"]

    if not isinstance(manifest, dict):
        return ["manifest root must be an object"]

    missing = sorted(REQUIRED_FIELDS - manifest.keys())
    if missing:
        return ["missing fields: " + ", ".join(missing)]

    if isinstance(manifest["schemaVersion"], bool) or manifest["schemaVersion"] != 1:
        errors.append("schemaVersion must be 1")
    if not isinstance(manifest["datasetId"], str) or not manifest["datasetId"].strip():
        errors.append("datasetId must be a non-empty string")
    if manifest["coordinateReferenceSystem"] != "EPSG:3857":
        errors.append("coordinateReferenceSystem must be EPSG:3857")
    if manifest["tileScheme"] != "XYZ":
        errors.append("tileScheme must be XYZ")
    if manifest["tileFormat"] != "RGHT":
        errors.append("tileFormat must be RGHT")
    if manifest["payloadCompression"] != "deflate":
        errors.append("payloadCompression must be deflate")
    if manifest["elevationUnit"] != "metre":
        errors.append("elevationUnit must be metre")
    if not isinstance(manifest["verticalDatum"], str) or not manifest["verticalDatum"].strip():
        errors.append("verticalDatum must be declared")
    if manifest["sampleEncoding"] != "float32":
        errors.append("sampleEncoding must be float32")

    resolution = manifest["tileResolution"]
    if (
        isinstance(resolution, bool)
        or not isinstance(resolution, int)
        or not MIN_TILE_RESOLUTION <= resolution <= MAX_TILE_RESOLUTION
    ):
        errors.append(
            f"tileResolution must be an integer from {MIN_TILE_RESOLUTION} "
            f"to {MAX_TILE_RESOLUTION}"
        )
    elif ((resolution - 1) & (resolution - 2)) != 0:
        errors.append("tileResolution must be 2^n + 1 to preserve shared tile edges")

    zooms = manifest["availableZooms"]
    if not isinstance(zooms, list):
        errors.append("availableZooms must be an array")
        zooms = []
        zooms_are_valid = False
    else:
        zooms_are_valid = all(
            isinstance(zoom, int) and not isinstance(zoom, bool) and 0 <= zoom <= 30
            for zoom in zooms
        )
        if not zooms_are_valid:
            errors.append("availableZooms contains an invalid zoom")
        elif len(set(zooms)) != len(zooms):
            errors.append("availableZooms contains duplicate levels")

    tiles = manifest["tiles"]
    if not isinstance(tiles, list):
        errors.append("tiles must be an array")
        tiles = []

    seen: set[tuple[int, int, int]] = set()
    tile_zooms: set[int] = set()

    for index, tile in enumerate(tiles):
        prefix = f"tiles[{index}]"
        if not isinstance(tile, dict):
            errors.append(f"{prefix} must be an object")
            continue

        required_tile_fields = {"z", "x", "y", "path", "checksum"}
        if required_tile_fields - tile.keys():
            errors.append(f"{prefix} is missing required fields")
            continue

        z, x, y = tile["z"], tile["x"], tile["y"]
        if any(isinstance(value, bool) or not isinstance(value, int) for value in (z, x, y)):
            errors.append(f"{prefix} z/x/y must be integers")
            continue
        if not 0 <= z <= 30:
            errors.append(f"{prefix}.z is outside [0, 30]")
            continue

        count = 1 << z
        if not 0 <= x < count or not 0 <= y < count:
            errors.append(f"{prefix} has invalid XYZ indices for zoom {z}")

        key = (z, x, y)
        if key in seen:
            errors.append(f"{prefix} duplicates tile {key}")
        seen.add(key)
        tile_zooms.add(z)

        path_value = tile["path"]
        if not isinstance(path_value, str) or not path_value.strip():
            errors.append(f"{prefix}.path must be a non-empty relative path")
        else:
            relative = PurePosixPath(path_value)
            if "\\" in path_value:
                errors.append(f"{prefix}.path must use forward slashes")
            elif relative.is_absolute() or ".." in relative.parts:
                errors.append(f"{prefix}.path must not escape the dataset directory")
            elif relative.suffix.lower() != ".rght":
                errors.append(f"{prefix}.path must use the .rght extension")
            elif path_value != f"tiles/{z}/{x}/{y}.rght":
                errors.append(f"{prefix}.path must match its XYZ identity")

        checksum = tile["checksum"]
        if not isinstance(checksum, str) or not re.fullmatch(r"[a-fA-F0-9]{64}", checksum):
            errors.append(f"{prefix}.checksum must be a SHA-256 hex string")

        for key_name in ("minimumElevation", "maximumElevation"):
            value = tile.get(key_name)
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                errors.append(f"{prefix}.{key_name} must be numeric")
            elif not abs(value) < float("inf"):
                errors.append(f"{prefix}.{key_name} must be finite")

    if zooms_are_valid and set(zooms) != tile_zooms:
        errors.append("availableZooms must match the zoom levels present in tiles")

    return errors


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: python validate_manifest.py <manifest.json>", file=sys.stderr)
        return 2

    path = Path(sys.argv[1])
    errors = validate(path)
    if errors:
        print(f"Manifest validation failed: {path}")
        for error in errors:
            print(f"- {error}")
        return 1

    print(f"Manifest validation passed: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
