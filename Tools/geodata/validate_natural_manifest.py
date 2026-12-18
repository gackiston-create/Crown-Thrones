#!/usr/bin/env python3
"""Validate a REGNARIS natural land-cover manifest and its PNG tile files."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path, PurePosixPath

import numpy as np
import rasterio

REQUIRED = {
    "schemaVersion",
    "datasetId",
    "sourceDataset",
    "sourceLicense",
    "sourceAttribution",
    "coordinateReferenceSystem",
    "tileScheme",
    "tileFormat",
    "resampling",
    "tileResolution",
    "availableZooms",
    "policy",
    "sourceManifests",
    "tiles",
}
def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate(manifest_path: Path, verify_files: bool = False) -> list[str]:
    errors: list[str] = []
    root = manifest_path.parent.resolve()
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"cannot read manifest: {exc}"]

    if not isinstance(manifest, dict):
        return ["manifest root must be an object"]
    missing = sorted(REQUIRED - manifest.keys())
    if missing:
        return ["missing fields: " + ", ".join(missing)]

    if isinstance(manifest["schemaVersion"], bool) or manifest["schemaVersion"] != 1:
        errors.append("schemaVersion must be 1")
    if manifest["coordinateReferenceSystem"] != "EPSG:3857":
        errors.append("coordinateReferenceSystem must be EPSG:3857")
    if manifest["tileScheme"] != "XYZ":
        errors.append("tileScheme must be XYZ")
    if manifest["tileFormat"] != "PNG RGBA":
        errors.append("tileFormat must be PNG RGBA")
    if not isinstance(manifest["sourceLicense"], str) or not manifest["sourceLicense"].strip():
        errors.append("sourceLicense must be declared")
    if not isinstance(manifest["sourceAttribution"], str) or not manifest["sourceAttribution"].strip():
        errors.append("sourceAttribution must be declared")
    if manifest["resampling"] != "nearest":
        errors.append("categorical rasters must use nearest resampling")
    resolution = manifest["tileResolution"]
    if (
        isinstance(resolution, bool)
        or not isinstance(resolution, int)
        or resolution < 17
        or resolution > 513
        or ((resolution - 1) & (resolution - 2)) != 0
    ):
        errors.append("tileResolution must be 2^n + 1 in [17, 513]")

    policy = manifest["policy"]
    expected_policy = {
        "cropland": "excluded",
        "builtUp": "excluded",
        "unknown": "transparent",
        "forest": "requires unmanaged forest-management class 11 and GHM v3 all-threats score exactly 0.0",
        "bareGround": "WorldCover class 60 requires an independent natural geology mask or GHM v3 2022 all-threats score of exactly 0.0",
        "vegetation": "WorldCover classes 20, 30, and 95 require an independent naturalness mask or GHM v3 2022 all-threats score of exactly 0.0",
        "water": "requires GLWD natural water classes or an independent natural hydrography mask/HydroRIVERS geometry",
        "wetland": "requires GLWD natural wetland classes or an independent natural wetland inventory",
        "snowAndIce": "WorldCover class 70 is observed snow/ice; optional climate filtering is supported; elevation alone never creates snow",
        "waterBodies": "GLWD classes 1, 2, 4, 5, and 7 accepted; reservoirs (3) and uncertain waterbodies (6) excluded",
        "rivers": "HydroRIVERS lines are removed over reservoirs (3), uncertain waterbodies (6), salt pans (32), and rice paddies (33)",
        "riverDetail": "HydroRIVERS ORD_STRA >= 6 at zoom 4, >= 5 at zoom 5, and >= 4 at zoom 6",
        "wetlands": "GLWD classes 8-27 and 29-31 accepted; salt pans (32) and rice paddies (33) excluded",
        "mangroves": "GLWD class 28 accepted as natural mangrove",
        "tundra": "WorldCover moss/lichen class 100 is mapped to tundra only with Köppen-Geiger polar classes ET (30) or EF (31)",
        "humanModification": "GHM v3 2022 all-threats score must be exactly 0.0; NoData remains unknown",
        "desert": "WorldCover class 60 is desert only with GHM v3 score 0.0 and Köppen-Geiger BWh (6) or BWk (5)",
    }
    if not isinstance(policy, dict) or any(
        policy.get(key) != value for key, value in expected_policy.items()
    ):
        errors.append("natural-only class policy is missing or unsafe")

    source_manifests = manifest["sourceManifests"]
    if not isinstance(source_manifests, dict):
        errors.append("sourceManifests must be an object")
        source_manifests = {}
    for source_name, entries in source_manifests.items():
        if not isinstance(source_name, str) or not isinstance(entries, list):
            errors.append("sourceManifests entries must be named arrays")
            continue
        for source_index, entry in enumerate(entries):
            if not isinstance(entry, dict):
                errors.append(f"source manifest {source_name}[{source_index}] must be an object")
                continue
            relative = entry.get("path")
            checksum = entry.get("sha256")
            if not isinstance(relative, str):
                errors.append(f"source manifest {source_name}[{source_index}] has no path")
                continue
            pure = PurePosixPath(relative)
            if pure.is_absolute() or any(part in {"", ".", ".."} for part in pure.parts):
                errors.append(f"source manifest {source_name}[{source_index}] has an unsafe path")
                continue
            source_file = (root / relative).resolve()
            if root not in source_file.parents:
                errors.append(f"source manifest {source_name}[{source_index}] escapes dataset")
                continue
            if not source_file.is_file():
                errors.append(f"source manifest file is missing: {relative}")
                continue
            if not isinstance(checksum, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", checksum):
                errors.append(f"source manifest {source_name}[{source_index}] has invalid SHA-256")
                continue
            if sha256_file(source_file) != checksum.lower():
                errors.append(f"source manifest SHA-256 mismatch: {relative}")
            if entry.get("provenanceOnly") is not True:
                errors.append(f"source manifest {relative} must be marked provenanceOnly")

    zooms = manifest["availableZooms"]
    if not isinstance(zooms, list) or any(
        isinstance(z, bool) or not isinstance(z, int) or z < 0 or z > 30
        for z in zooms
    ):
        errors.append("availableZooms must contain valid XYZ zoom integers")
        zooms = []
    if len(set(zooms)) != len(zooms):
        errors.append("availableZooms contains duplicates")

    tiles = manifest["tiles"]
    if not isinstance(tiles, list):
        return errors + ["tiles must be an array"]

    seen: set[tuple[int, int, int]] = set()
    populated_zooms: set[int] = set()
    for index, tile in enumerate(tiles):
        if not isinstance(tile, dict):
            errors.append(f"tile {index} must be an object")
            continue
        try:
            z, x, y = tile["z"], tile["x"], tile["y"]
            if any(isinstance(v, bool) or not isinstance(v, int) for v in (z, x, y)):
                raise ValueError("XYZ values must be integers")
            if z < 0 or z > 30 or x < 0 or y < 0 or x >= (1 << z) or y >= (1 << z):
                raise ValueError("XYZ values are outside their zoom range")
            key = (z, x, y)
            if key in seen:
                raise ValueError("duplicate XYZ tile")
            seen.add(key)
            populated_zooms.add(z)
            if z not in zooms:
                raise ValueError("tile zoom is not listed in availableZooms")

            relative = tile["path"]
            if not isinstance(relative, str):
                raise ValueError("tile path must be a string")
            pure = PurePosixPath(relative)
            if pure.is_absolute() or any(part in {"", ".", ".."} for part in pure.parts):
                raise ValueError("tile path is unsafe")
            expected_path = f"tiles/{z}/{x}/{y}.png"
            if relative != expected_path:
                raise ValueError("tile path does not match XYZ identity")

            checksum = tile["checksum"]
            if not isinstance(checksum, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", checksum):
                raise ValueError("tile SHA-256 is invalid")
            if tile.get("width") != resolution or tile.get("height") != resolution:
                raise ValueError("tile dimensions do not match tileResolution")

            if verify_files:
                file_path = (root / relative).resolve()
                if root not in file_path.parents:
                    raise ValueError("tile path escapes dataset directory")
                if not file_path.is_file():
                    raise ValueError("tile file is missing")
                if sha256_file(file_path) != checksum.lower():
                    raise ValueError("tile SHA-256 does not match manifest")
                with rasterio.open(file_path) as image:
                    if image.count != 4 or image.dtypes != ("uint8",) * 4:
                        raise ValueError("PNG must contain four uint8 RGBA bands")
                    if image.width != resolution or image.height != resolution:
                        raise ValueError("PNG dimensions do not match manifest")
                    rgba = np.stack(
                        [image.read(band) for band in range(1, 5)], axis=-1
                    )
                    alpha = rgba[:, :, 3]
                    visible = alpha > 0
                    palette = {
                        (43, 91, 48, 255), (116, 128, 62, 255),
                        (151, 158, 91, 255), (157, 139, 111, 255),
                        (226, 236, 241, 255), (53, 111, 151, 255),
                        (83, 129, 111, 255), (47, 105, 83, 255),
                        (112, 132, 91, 255), (151, 158, 151, 255), (211, 176, 117, 255),
                    }
                    if visible.any():
                        observed = np.unique(rgba[visible].reshape(-1, 4), axis=0)
                        if any(tuple(int(v) for v in color) not in palette for color in observed):
                            raise ValueError("PNG contains an unknown natural class colour")
                    if np.any((alpha != 0) & (alpha != 255)):
                        raise ValueError("PNG alpha must be binary: 0 or 255")
        except (KeyError, TypeError, ValueError, OSError) as exc:
            errors.append(f"tile {index}: {exc}")

    if populated_zooms != set(zooms):
        errors.append("availableZooms must match populated tile zoom levels")
    if not tiles:
        errors.append("natural land-cover manifest has no tiles")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--verify-files", action="store_true")
    args = parser.parse_args()
    errors = validate(args.manifest, args.verify_files)
    if errors:
        print("Natural land-cover validation failed:")
        for error in errors:
            print(f"- {error}")
        return 1
    print("Natural land-cover manifest validation passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
