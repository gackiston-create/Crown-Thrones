#!/usr/bin/env python3
"""Validate a REGNARIS terrain manifest and optionally verify every RGHT tile."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import struct
import sys
import zlib
from pathlib import Path, PurePosixPath

MIN_TILE_RESOLUTION = 17
MAX_TILE_RESOLUTION = 1025
RGHT_HEADER = struct.Struct("<4sHHIIfffI")

REQUIRED_FIELDS = {
    "schemaVersion",
    "datasetId",
    "coordinateReferenceSystem",
    "tileScheme",
    "tileFormat",
    "tileFormatVersion",
    "payloadCompression",
    "elevationUnit",
    "verticalDatum",
    "sampleEncoding",
    "tileResolution",
    "availableZooms",
    "tiles",
}


def validate(
    manifest_path: Path,
    verify_files: bool = False,
    require_global_coverage: bool = False,
    require_seam_metrics: bool = False,
    max_seam_mismatch_metres: float = 0.05,
    verify_seams: bool = False,
) -> list[str]:
    errors: list[str] = []
    if (isinstance(max_seam_mismatch_metres, bool)
            or not isinstance(max_seam_mismatch_metres, (int, float))
            or not math.isfinite(max_seam_mismatch_metres)
            or max_seam_mismatch_metres < 0):
        return ["max_seam_mismatch_metres must be a finite non-negative number"]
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
    if isinstance(manifest["tileFormatVersion"], bool) or manifest["tileFormatVersion"] != 1:
        errors.append("tileFormatVersion must be 1")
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

        required_tile_fields = {"z", "x", "y", "path", "formatVersion", "sizeBytes", "crc32", "checksum"}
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

        if isinstance(tile["formatVersion"], bool) or tile["formatVersion"] != 1:
            errors.append(f"{prefix}.formatVersion must be 1")
        size_bytes = tile["sizeBytes"]
        if isinstance(size_bytes, bool) or not isinstance(size_bytes, int) or size_bytes <= 0:
            errors.append(f"{prefix}.sizeBytes must be a positive integer")
        crc32 = tile["crc32"]
        if isinstance(crc32, bool) or not isinstance(crc32, int) or not 0 <= crc32 <= 0xFFFFFFFF:
            errors.append(f"{prefix}.crc32 must be an unsigned 32-bit integer")

        checksum = tile["checksum"]
        if not isinstance(checksum, str) or not re.fullmatch(r"[a-fA-F0-9]{64}", checksum):
            errors.append(f"{prefix}.checksum must be a SHA-256 hex string")

        for key_name in ("minimumElevation", "maximumElevation"):
            value = tile.get(key_name)
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                errors.append(f"{prefix}.{key_name} must be numeric")
            elif not math.isfinite(value):
                errors.append(f"{prefix}.{key_name} must be finite")

    if zooms_are_valid and set(zooms) != tile_zooms:
        errors.append("availableZooms must match the zoom levels present in tiles")

    if require_global_coverage:
        if not zooms_are_valid or not zooms:
            errors.append("global coverage requires at least one valid available zoom")
        else:
            counts: dict[int, int] = {}
            for zoom, _x, _y in seen:
                counts[zoom] = counts.get(zoom, 0) + 1
            for zoom in sorted(zooms):
                expected = 1 << (2 * zoom)
                actual = counts.get(zoom, 0)
                if actual != expected:
                    errors.append(
                        f"zoom {zoom} is not globally complete: "
                        f"found {actual} of {expected} XYZ tiles"
                    )

    seam_metrics = manifest.get("sharedEdgeMetrics")
    if require_seam_metrics or verify_seams or seam_metrics is not None:
        if not isinstance(seam_metrics, dict):
            if require_seam_metrics:
                errors.append("sharedEdgeMetrics is required for seam acceptance")
        else:
            required_metrics = (
                "sharedEdges", "eastWestEdges", "northSouthEdges",
                "antimeridianEdges", "maximumRawMismatchMetres",
                "maximumPostMismatchMetres", "edgePolicy",
            )
            missing_metrics = [name for name in required_metrics if name not in seam_metrics]
            if missing_metrics:
                errors.append("sharedEdgeMetrics is missing: " + ", ".join(missing_metrics))
            else:
                edge_counts = (
                    seam_metrics["sharedEdges"],
                    seam_metrics["eastWestEdges"],
                    seam_metrics["northSouthEdges"],
                    seam_metrics["antimeridianEdges"],
                )
                if any(isinstance(value, bool) or not isinstance(value, int) or value < 0
                       for value in edge_counts):
                    errors.append("sharedEdgeMetrics edge counts must be non-negative integers")
                elif edge_counts[0] != sum(edge_counts[1:]):
                    errors.append("sharedEdgeMetrics.sharedEdges must equal the sum of edge types")

                for metric_name in ("maximumRawMismatchMetres", "maximumPostMismatchMetres"):
                    value = seam_metrics[metric_name]
                    if (isinstance(value, bool) or not isinstance(value, (int, float))
                            or not math.isfinite(value) or value < 0):
                        errors.append(f"sharedEdgeMetrics.{metric_name} must be finite and non-negative")
                if seam_metrics["edgePolicy"] != "mean-shared-edge-with-two-sample-fade":
                    errors.append("sharedEdgeMetrics edgePolicy is unsupported")

                post_mismatch = seam_metrics["maximumPostMismatchMetres"]
                if (isinstance(post_mismatch, (int, float)) and not isinstance(post_mismatch, bool)
                        and math.isfinite(post_mismatch)
                        and post_mismatch > max_seam_mismatch_metres):
                    errors.append(
                        "post-harmonization seam mismatch exceeds "
                        f"{max_seam_mismatch_metres:.3f} m"
                    )

                if require_global_coverage and zooms_are_valid:
                    expected_east_west = 0
                    expected_north_south = 0
                    expected_antimeridian = 0
                    for zoom in zooms:
                        count = 1 << zoom
                        expected_east_west += count * (count - 1)
                        expected_north_south += count * (count - 1)
                        if count > 1:
                            expected_antimeridian += count
                    expected_shared = (
                        expected_east_west + expected_north_south + expected_antimeridian
                    )
                    expected_counts = (
                        expected_shared, expected_east_west,
                        expected_north_south, expected_antimeridian,
                    )
                    if all(isinstance(value, int) and not isinstance(value, bool)
                           for value in edge_counts) and edge_counts != expected_counts:
                        errors.append(
                            "sharedEdgeMetrics counts do not cover every global "
                            f"XYZ neighbor: found {edge_counts}, expected {expected_counts}"
                        )

    if verify_seams and not verify_files:
        errors.append("--verify-seams requires --verify-files")
    if errors or not verify_files:
        return errors

    if not isinstance(resolution, int) or isinstance(resolution, bool):
        return errors

    dataset_root = manifest_path.parent
    expected_payload_bytes = resolution * resolution * 4
    maximum_file_bytes = (
        expected_payload_bytes + RGHT_HEADER.size + (1024 * 1024)
    )
    seam_edges: dict[tuple[int, int, int], tuple] = {}
    if verify_seams:
        import numpy as np

    for index, tile in enumerate(tiles):
        path_value = tile.get("path")
        if not isinstance(path_value, str):
            continue

        tile_path = dataset_root.joinpath(*PurePosixPath(path_value).parts)
        prefix = f"tiles[{index}]"
        try:
            file_size = tile_path.stat().st_size
            if file_size != tile["sizeBytes"]:
                errors.append(f"{prefix} file size does not match the manifest")
                continue
            if file_size < RGHT_HEADER.size or file_size > maximum_file_bytes:
                errors.append(f"{prefix} file size is outside the permitted range")
                continue

            raw = tile_path.read_bytes()
            digest = hashlib.sha256(raw).hexdigest()
            if digest.lower() != tile["checksum"].lower():
                errors.append(f"{prefix} SHA-256 does not match the manifest")
                continue

            magic, version, flags, width, height, minimum, maximum, nodata, crc = (
                RGHT_HEADER.unpack(raw[: RGHT_HEADER.size])
            )
            if magic != b"RGHT" or version != tile["formatVersion"] or version != manifest["tileFormatVersion"] or flags != 1:
                errors.append(f"{prefix} has an unsupported RGHT header")
                continue
            if crc != tile["crc32"]:
                errors.append(f"{prefix} CRC32 does not match the manifest")
                continue
            if width != resolution or height != resolution:
                errors.append(f"{prefix} dimensions do not match tileResolution")
                continue
            if not math.isfinite(minimum) or not math.isfinite(maximum) or minimum > maximum:
                errors.append(f"{prefix} has an invalid elevation range")
                continue
            if not math.isnan(nodata):
                errors.append(f"{prefix} must use a NaN NoData marker")
                continue
            if (
                abs(minimum - float(tile["minimumElevation"])) > 0.05
                or abs(maximum - float(tile["maximumElevation"])) > 0.05
            ):
                errors.append(f"{prefix} elevation range does not match the manifest")
                continue

            decompressor = zlib.decompressobj(wbits=-15)
            payload = decompressor.decompress(raw[RGHT_HEADER.size :], expected_payload_bytes + 1)
            if len(payload) > expected_payload_bytes or decompressor.unconsumed_tail:
                errors.append(f"{prefix} compressed payload exceeds expected dimensions")
                continue
            payload += decompressor.flush()
            if (
                not decompressor.eof
                or decompressor.unused_data
                or len(payload) != expected_payload_bytes
            ):
                errors.append(f"{prefix} payload length or DEFLATE stream is invalid")
                continue
            if zlib.crc32(payload) & 0xFFFFFFFF != crc:
                errors.append(f"{prefix} CRC32 does not match the RGHT header")
            elif verify_seams:
                values = np.frombuffer(payload, dtype="<f4").reshape(height, width)
                seam_edges[(tile["z"], tile["x"], tile["y"])] = (
                    values[:, 0].copy(),
                    values[:, -1].copy(),
                    values[0, :].copy(),
                    values[-1, :].copy(),
                )
        except (OSError, KeyError, TypeError, ValueError, struct.error, zlib.error) as exc:
            errors.append(f"{prefix} could not be verified: {exc}")

    if verify_seams:
        actual_counts = {
            "eastWestEdges": 0,
            "northSouthEdges": 0,
            "antimeridianEdges": 0,
        }
        actual_maximum_mismatch = 0.0
        mismatched_nodata_samples = 0

        def compare_edges(edge_a, edge_b, label: str) -> None:
            nonlocal actual_maximum_mismatch, mismatched_nodata_samples
            valid_a = np.isfinite(edge_a)
            valid_b = np.isfinite(edge_b)
            mismatched_nodata_samples += int(np.count_nonzero(valid_a != valid_b))
            both = valid_a & valid_b
            if both.any():
                actual_maximum_mismatch = max(
                    actual_maximum_mismatch,
                    float(np.max(np.abs(
                        edge_a[both].astype(np.float64) -
                        edge_b[both].astype(np.float64)
                    ))),
                )

        for zoom in sorted(tile_zooms):
            count = 1 << zoom
            for y in range(count):
                for x in range(count):
                    key = (zoom, x, y)
                    if key not in seam_edges:
                        continue
                    west, east, north, south = seam_edges[key]

                    right_key = (zoom, x + 1, y)
                    if x + 1 < count and right_key in seam_edges:
                        compare_edges(east, seam_edges[right_key][0], "east-west")
                        actual_counts["eastWestEdges"] += 1

                    # Wrap the last XYZ column back to the first at +/-180°.
                    if count > 1 and x == count - 1:
                        wrap_key = (zoom, 0, y)
                        if wrap_key in seam_edges:
                            compare_edges(east, seam_edges[wrap_key][0], "antimeridian")
                            actual_counts["antimeridianEdges"] += 1

                    below_key = (zoom, x, y + 1)
                    if y + 1 < count and below_key in seam_edges:
                        compare_edges(south, seam_edges[below_key][2], "north-south")
                        actual_counts["northSouthEdges"] += 1

        actual_shared_edges = sum(actual_counts.values())
        if mismatched_nodata_samples:
            errors.append(
                "persisted shared edges have "
                f"{mismatched_nodata_samples} mismatched NoData samples"
            )
        if actual_maximum_mismatch > max_seam_mismatch_metres:
            errors.append(
                "persisted post-harmonization edge mismatch exceeds "
                f"{max_seam_mismatch_metres:.3f} m "
                f"(measured {actual_maximum_mismatch:.6f} m)"
            )

        if isinstance(seam_metrics, dict):
            reported = {
                "eastWestEdges": seam_metrics.get("eastWestEdges"),
                "northSouthEdges": seam_metrics.get("northSouthEdges"),
                "antimeridianEdges": seam_metrics.get("antimeridianEdges"),
                "sharedEdges": seam_metrics.get("sharedEdges"),
            }
            observed = {
                **actual_counts,
                "sharedEdges": actual_shared_edges,
            }
            if reported != observed:
                errors.append(
                    "persisted seam edge counts do not match manifest metrics: "
                    f"reported {reported}, observed {observed}"
                )
            reported_mismatch = seam_metrics.get("maximumPostMismatchMetres")
            if (
                isinstance(reported_mismatch, (int, float))
                and not isinstance(reported_mismatch, bool)
                and math.isfinite(reported_mismatch)
                and abs(float(reported_mismatch) - actual_maximum_mismatch) > 1e-6
            ):
                errors.append(
                    "persisted seam mismatch does not match the generator report: "
                    f"reported {reported_mismatch}, observed {actual_maximum_mismatch}"
                )

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument(
        "--verify-files",
        action="store_true",
        help="Verify every tile SHA-256, RGHT header, DEFLATE payload, and CRC32.",
    )
    parser.add_argument(
        "--require-global-coverage",
        action="store_true",
        help="Require every XYZ tile at every declared zoom level (complete world coverage).",
    )
    parser.add_argument(
        "--require-seam-metrics",
        action="store_true",
        help="Require measured shared-edge metrics and full global neighbor-edge coverage.",
    )
    parser.add_argument(
        "--max-seam-mismatch-metres",
        type=float,
        default=0.05,
        help="Maximum allowed measured post-harmonization height mismatch in metres.",
    )
    parser.add_argument(
        "--verify-seams",
        action="store_true",
        help="Decode tile edge samples and independently verify persisted neighbor seams.",
    )
    args = parser.parse_args()

    errors = validate(
        args.manifest,
        verify_files=args.verify_files,
        require_global_coverage=args.require_global_coverage,
        require_seam_metrics=args.require_seam_metrics,
        max_seam_mismatch_metres=args.max_seam_mismatch_metres,
        verify_seams=args.verify_seams,
    )
    if errors:
        print(f"Manifest validation failed: {args.manifest}")
        for error in errors:
            print(f"- {error}")
        return 1

    print(f"Manifest validation passed: {args.manifest}")
    if args.verify_files:
        print("All RGHT tile files passed SHA-256, header, DEFLATE, and CRC32 checks.")
    if args.require_global_coverage:
        print("Every declared zoom level has complete global XYZ tile coverage.")
    if args.require_seam_metrics:
        print("Measured shared-edge metrics and global neighbor coverage passed.")
    if args.verify_seams:
        print("Every persisted shared tile edge, including the antimeridian, passed direct sample verification.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
