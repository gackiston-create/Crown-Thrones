#!/usr/bin/env python3
"""Validate global polygon-derived land/water PNG tile manifests."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path, PurePosixPath

MIN_RESOLUTION = 17
MAX_RESOLUTION = 1025


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate(manifest_path: Path, verify_files: bool = False,
             require_global_coverage: bool = False) -> list[str]:
    errors: list[str] = []
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"cannot read land/water manifest: {exc}"]
    if not isinstance(manifest, dict):
        return ["manifest root must be an object"]

    required = {
        "schemaVersion", "datasetId", "coordinateReferenceSystem",
        "tileScheme", "tileFormat", "sampleMeaning", "sampleEncoding", "tileResolution",
        "availableZooms", "polygonSource", "polygonLevels",
        "sourceManifest", "geometryValidation", "tiles",
    }
    missing = sorted(required - manifest.keys())
    if missing:
        return ["missing fields: " + ", ".join(missing)]

    if manifest["schemaVersion"] != 1:
        errors.append("schemaVersion must be 1")
    if manifest["coordinateReferenceSystem"] != "EPSG:3857":
        errors.append("coordinateReferenceSystem must be EPSG:3857")
    if manifest["tileScheme"] != "XYZ" or manifest["tileFormat"] != "PNG-L":
        errors.append("tile scheme/format must be XYZ/PNG-L")
    if manifest["sampleMeaning"] != {"0": "water", "255": "land"}:
        errors.append("sampleMeaning must map 0 to water and 255 to land")
    if manifest["sampleEncoding"] != "UNorm8-0-water-255-land":
        errors.append("sampleEncoding must be UNorm8-0-water-255-land")

    resolution = manifest["tileResolution"]
    if (isinstance(resolution, bool) or not isinstance(resolution, int)
            or not MIN_RESOLUTION <= resolution <= MAX_RESOLUTION
            or ((resolution - 1) & (resolution - 2)) != 0):
        errors.append("tileResolution must be 2^n + 1 in the supported range")

    zooms = manifest["availableZooms"]
    zooms_valid = (
        isinstance(zooms, list)
        and bool(zooms)
        and all(isinstance(z, int) and not isinstance(z, bool) and 0 <= z <= 12 for z in zooms)
        and len(set(zooms)) == len(zooms)
    )
    if not zooms_valid:
        errors.append("availableZooms must contain unique integer zooms in [0, 12]")

    if manifest["polygonLevels"] != ["L1", "L2", "L3", "L4", "L5"]:
        errors.append("polygonLevels must preserve the GSHHG L1-L4 hierarchy")

    source_name = manifest["sourceManifest"]
    if not isinstance(source_name, str) or not source_name:
        errors.append("sourceManifest must be a relative filename")
    else:
        source_path = PurePosixPath(source_name)
        if source_path.is_absolute() or ".." in source_path.parts:
            errors.append("sourceManifest must remain inside the dataset directory")
        else:
            try:
                source = json.loads(
                    manifest_path.parent.joinpath(*source_path.parts).read_text(encoding="utf-8")
                )
                if not isinstance(source, dict):
                    errors.append("GSHHG source provenance root must be an object")
                else:
                    if source.get("datasetId") != "gshhg-2.3.7-full-land-water-polygons":
                        errors.append("source provenance is not the expected GSHHG dataset")
                    if source.get("humanMadeLayersImported") is not False:
                        errors.append("source provenance does not enforce natural-only layers")
                    retained_licenses = source.get("licenseFilesRetainedInDerivedArtifact")
                    if not isinstance(retained_licenses, list) or not retained_licenses:
                        errors.append("derived artifact does not retain the GSHHG license text")
                    else:
                        for license_name in retained_licenses:
                            if not isinstance(license_name, str):
                                errors.append("GSHHG retained license path must be a string")
                                continue
                            license_path = PurePosixPath(license_name)
                            if license_path.is_absolute() or ".." in license_path.parts:
                                errors.append("GSHHG retained license path escapes the dataset directory")
                            elif not manifest_path.parent.joinpath(*license_path.parts).is_file():
                                errors.append(f"GSHHG retained license file is missing: {license_name}")
                    if source.get("license") != "GNU Lesser General Public License (LGPL)":
                        errors.append("GSHHG license attribution is missing or incorrect")
                    digest = source.get("archiveSha256")
                    if not isinstance(digest, str) or len(digest) != 64 or any(
                        character not in "0123456789abcdefABCDEF" for character in digest
                    ):
                        errors.append("GSHHG source archive SHA-256 is missing or invalid")
                    levels = source.get("levels")
                    if not isinstance(levels, dict) or "Antarctica ice-front" not in str(levels.get("5", "")):
                        errors.append("GSHHG Antarctic ice-front provenance is missing")
                    if not isinstance(levels, dict) or "not selected" not in str(levels.get("6", "")):
                        errors.append("GSHHG alternative Antarctic grounding-line status is missing")
            except (OSError, json.JSONDecodeError, AttributeError) as exc:
                errors.append(f"cannot verify GSHHG source provenance: {exc}")

    geometry_report_name = manifest["geometryValidation"]
    if not isinstance(geometry_report_name, str) or not geometry_report_name or "/" in geometry_report_name or "\\" in geometry_report_name:
        errors.append("geometryValidation must be a local report filename")
    else:
        try:
            geometry_report = json.loads((manifest_path.parent / geometry_report_name).read_text(encoding="utf-8"))
            if not isinstance(geometry_report, list) or len(geometry_report) != 5:
                errors.append("geometry validation report must contain all five GSHHG levels")
            else:
                for level_report in geometry_report:
                    if not isinstance(level_report, dict) or level_report.get("invalidAfterRepair") != 0:
                        errors.append("geometry validation report contains invalid or missing repaired geometry")
                        break
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"cannot read geometry validation report: {exc}")

    tiles = manifest["tiles"]
    if not isinstance(tiles, list):
        return errors + ["tiles must be an array"]

    seen: set[tuple[int, int, int]] = set()
    populated_zooms: set[int] = set()
    for index, record in enumerate(tiles):
        prefix = f"tiles[{index}]"
        if not isinstance(record, dict):
            errors.append(f"{prefix} must be an object")
            continue
        try:
            z, x, y = record["z"], record["x"], record["y"]
        except KeyError:
            errors.append(f"{prefix} is missing XYZ identity")
            continue
        if any(isinstance(v, bool) or not isinstance(v, int) for v in (z, x, y)):
            errors.append(f"{prefix} XYZ identity must be integer")
            continue
        if not 0 <= z <= 12 or not 0 <= x < (1 << z) or not 0 <= y < (1 << z):
            errors.append(f"{prefix} has invalid XYZ indices")
            continue
        key = (z, x, y)
        if key in seen:
            errors.append(f"{prefix} duplicates tile {key}")
        seen.add(key)
        populated_zooms.add(z)

        relative = record.get("path")
        checksum = record.get("sha256")
        if not isinstance(relative, str) or relative != f"tiles/{z}/{x}/{y}.png":
            errors.append(f"{prefix}.path does not match XYZ identity")
            continue
        if not isinstance(checksum, str) or len(checksum) != 64 or any(
            char not in "0123456789abcdefABCDEF" for char in checksum
        ):
            errors.append(f"{prefix}.sha256 must be a SHA-256 hex digest")
            continue
        for field in ("landPixels", "waterPixels"):
            value = record.get(field)
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                errors.append(f"{prefix}.{field} must be a non-negative integer")
        land_pixels = record.get("landPixels")
        water_pixels = record.get("waterPixels")
        if (
            isinstance(resolution, int) and not isinstance(resolution, bool)
            and isinstance(land_pixels, int) and not isinstance(land_pixels, bool)
            and isinstance(water_pixels, int) and not isinstance(water_pixels, bool)
            and land_pixels + water_pixels != resolution * resolution
        ):
            errors.append(f"{prefix} pixel counts do not equal tileResolution squared")

        if verify_files and not errors:
            tile_path = manifest_path.parent / relative
            try:
                if sha256_file(tile_path).lower() != checksum.lower():
                    errors.append(f"{prefix} SHA-256 mismatch")
                    continue
                from PIL import Image
                with Image.open(tile_path) as image:
                    if image.mode != "L" or image.size != (resolution, resolution):
                        errors.append(f"{prefix} PNG mode or dimensions are invalid")
                        continue
                    values = set(image.getdata())
                    if not values.issubset({0, 255}):
                        errors.append(f"{prefix} contains values outside 0/255 land-water encoding")
            except (OSError, ValueError) as exc:
                errors.append(f"{prefix} could not be verified: {exc}")

    if zooms_valid and populated_zooms != set(zooms):
        errors.append("availableZooms must match populated zoom levels")
    if require_global_coverage and zooms_valid:
        counts: dict[int, int] = {}
        for z, _x, _y in seen:
            counts[z] = counts.get(z, 0) + 1
        for z in sorted(zooms):
            expected = 1 << (2 * z)
            if counts.get(z, 0) != expected:
                errors.append(
                    f"zoom {z} is not globally complete: "
                    f"found {counts.get(z, 0)} of {expected} XYZ tiles"
                )
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--verify-files", action="store_true")
    parser.add_argument("--require-global-coverage", action="store_true")
    args = parser.parse_args()
    errors = validate(args.manifest, args.verify_files, args.require_global_coverage)
    if errors:
        print(f"Land/water manifest validation failed: {args.manifest}")
        for error in errors:
            print(f"- {error}")
        return 1
    print(f"Land/water manifest validation passed: {args.manifest}")
    if args.require_global_coverage:
        print("Every declared zoom has complete global XYZ coverage.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
