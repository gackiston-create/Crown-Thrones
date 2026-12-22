#!/usr/bin/env python3
"""Build runtime RGHT float32 tiles from one or more source elevation rasters.

Each file has a 32-byte little-endian header followed by row-major float32
samples. Raster row zero is the tile's north edge. Adjacent tile samples are
positioned on common geographic edges.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import struct
import sys
import zlib
from contextlib import ExitStack
from pathlib import Path

from regnaris_geodata.mercator import (
    mercator_bounds_to_tile_range,
    tile_bounds_mercator,
)

HEADER = struct.Struct("<4sHHIIfffI")
MAGIC = b"RGHT"
FORMAT_VERSION = 1


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_rght_tile(path: Path, samples, overwrite: bool) -> tuple[float, float]:
    import numpy as np

    if path.exists() and not overwrite:
        raise FileExistsError(f"{path} already exists; use --overwrite to replace it")

    values = np.asarray(samples, dtype="<f4", order="C")
    if values.ndim != 2 or values.shape[0] < 2 or values.shape[1] < 2:
        raise ValueError("RGHT tile samples must be a 2D array, at least 2 by 2")
    if np.isinf(values).any():
        raise ValueError("RGHT tile cannot contain infinite elevation samples")

    valid = values[np.isfinite(values)]
    if valid.size == 0:
        raise ValueError("RGHT tile contains no valid samples")

    minimum = float(valid.min())
    maximum = float(valid.max())
    payload = values.tobytes(order="C")
    checksum = zlib.crc32(payload) & 0xFFFFFFFF

    compressor = zlib.compressobj(level=6, method=zlib.DEFLATED, wbits=-15)
    compressed_payload = compressor.compress(payload) + compressor.flush()

    height, width = values.shape
    header = HEADER.pack(
        MAGIC, FORMAT_VERSION, 1, width, height,
        minimum, maximum, float("nan"), checksum,
    )

    temporary_path = path.with_suffix(path.suffix + ".tmp")
    with temporary_path.open("wb") as stream:
        stream.write(header)
        stream.write(compressed_payload)
        stream.flush()
    temporary_path.replace(path)
    return minimum, maximum




def _read_rght_samples(path: Path):
    import numpy as np

    raw = path.read_bytes()
    if len(raw) < HEADER.size:
        raise ValueError(f"RGHT tile is shorter than its header: {path}")
    magic, version, flags, width, height, _minimum, _maximum, _nodata, expected_crc = (
        HEADER.unpack(raw[: HEADER.size])
    )
    if magic != MAGIC or version != FORMAT_VERSION:
        raise ValueError(f"Unsupported RGHT tile while harmonizing edges: {path}")
    payload = (
        zlib.decompress(raw[HEADER.size :], wbits=-15)
        if flags & 1 else raw[HEADER.size :]
    )
    if zlib.crc32(payload) & 0xFFFFFFFF != expected_crc:
        raise ValueError(f"RGHT CRC mismatch before edge harmonization: {path}")
    samples = np.frombuffer(payload, dtype="<f4")
    if samples.size != width * height:
        raise ValueError(f"RGHT dimensions do not match payload: {path}")
    return samples.reshape(height, width).copy()


def harmonize_shared_edges(
    tile_records: list[dict],
    output_dir: Path,
    blend_samples: int = 2,
) -> dict[str, float | int | str]:
    """Make every shared XYZ edge deterministic while preserving RGHT v1.

    Each shared edge is replaced by the mean of its two source samples. The
    correction fades into the first two interior rows/columns so the edge fix
    does not create a one-sample ridge. Processing two adjacent tile rows at a
    time keeps memory bounded even for large tile pyramids.
    """
    import numpy as np

    if blend_samples < 0:
        raise ValueError("blend_samples cannot be negative")

    grouped: dict[int, dict[int, dict[int, dict]]] = {}
    for record in tile_records:
        grouped.setdefault(record["z"], {}).setdefault(record["y"], {})[
            record["x"]
        ] = record

    edge_count = 0
    maximum_before = 0.0
    maximum_after = 0.0
    east_west_edges = 0
    north_south_edges = 0
    antimeridian_edges = 0

    def reconcile(edge_a, edge_b, inner_a, inner_b, edge_type: str):
        nonlocal maximum_before, maximum_after, edge_count
        nonlocal east_west_edges, north_south_edges, antimeridian_edges
        a = edge_a.copy()
        b = edge_b.copy()
        valid_a = np.isfinite(a)
        valid_b = np.isfinite(b)
        both = valid_a & valid_b
        only_a = valid_a & ~valid_b
        only_b = valid_b & ~valid_a

        if both.any():
            maximum_before = max(
                maximum_before,
                float(np.max(np.abs(a[both].astype(np.float64) -
                                    b[both].astype(np.float64)))),
            )
        shared = np.full(a.shape, np.nan, dtype=np.float32)
        shared[both] = (
            (a[both].astype(np.float64) + b[both].astype(np.float64)) * 0.5
        ).astype(np.float32)
        shared[only_a] = a[only_a]
        shared[only_b] = b[only_b]

        delta_a = np.zeros(a.shape, dtype=np.float32)
        delta_b = np.zeros(b.shape, dtype=np.float32)
        delta_a[both] = shared[both] - a[both]
        delta_b[both] = shared[both] - b[both]
        edge_a[:] = shared
        edge_b[:] = shared

        post_valid = np.isfinite(edge_a) & np.isfinite(edge_b)
        if post_valid.any():
            maximum_after = max(
                maximum_after,
                float(np.max(np.abs(
                    edge_a[post_valid].astype(np.float64) -
                    edge_b[post_valid].astype(np.float64)
                ))),
            )

        if edge_type == "east-west":
            east_west_edges += 1
        elif edge_type == "north-south":
            north_south_edges += 1
        elif edge_type == "antimeridian":
            antimeridian_edges += 1
        else:
            raise ValueError(f"unknown shared-edge type: {edge_type}")
        edge_count += 1

        for depth in range(1, blend_samples + 1):
            weight = (blend_samples + 1 - depth) / (blend_samples + 1)
            row_a = inner_a(depth)
            row_b = inner_b(depth)
            mask_a = both & np.isfinite(row_a)
            mask_b = both & np.isfinite(row_b)
            row_a[mask_a] += delta_a[mask_a] * weight
            row_b[mask_b] += delta_b[mask_b] * weight
        edge_count += 1

    def write_row(row):
        for record, samples in row.values():
            path = output_dir / record["path"]
            minimum, maximum = write_rght_tile(path, samples, overwrite=True)
            record["minimumElevation"] = minimum
            record["maximumElevation"] = maximum
            record["formatVersion"] = FORMAT_VERSION
            record["sizeBytes"] = path.stat().st_size
            record["crc32"] = HEADER.unpack(path.read_bytes()[: HEADER.size])[-1]
            record["checksum"] = sha256_file(path)

    for zoom, rows in sorted(grouped.items()):
        previous_y = None
        previous_row = None
        for y, records in sorted(rows.items()):
            current_row = {
                x: (record, _read_rght_samples(output_dir / record["path"]))
                for x, record in sorted(records.items())
            }

            # Reconcile west/east edges for every adjacent pair in this row.
            for x in sorted(current_row):
                if x + 1 not in current_row:
                    continue
                left_samples = current_row[x][1]
                right_samples = current_row[x + 1][1]
                reconcile(
                    left_samples[:, -1],
                    right_samples[:, 0],
                    lambda depth, samples=left_samples: samples[:, -1 - depth],
                    lambda depth, samples=right_samples: samples[:, depth],
                    "east-west",
                )

            # The first and last XYZ columns meet at the antimeridian. Treat
            # that wrap edge exactly like any other shared edge.
            tile_count = 1 << zoom
            if tile_count > 1 and 0 in current_row and (tile_count - 1) in current_row:
                eastern_samples = current_row[tile_count - 1][1]
                western_samples = current_row[0][1]
                reconcile(
                    eastern_samples[:, -1],
                    western_samples[:, 0],
                    lambda depth, samples=eastern_samples: samples[:, -1 - depth],
                    lambda depth, samples=western_samples: samples[:, depth],
                    "antimeridian",
                )

            if previous_row is not None:
                if y == previous_y + 1:
                    # Reconcile south/north edges between adjacent rows.
                    for x in sorted(set(previous_row) & set(current_row)):
                        north_samples = previous_row[x][1]
                        south_samples = current_row[x][1]
                        reconcile(
                            north_samples[-1, :],
                            south_samples[0, :],
                            lambda depth, samples=north_samples: samples[-1 - depth, :],
                            lambda depth, samples=south_samples: samples[depth, :],
                            "north-south",
                        )
                write_row(previous_row)

            previous_row = current_row
            previous_y = y

        if previous_row is not None:
            write_row(previous_row)

    return {
        "sharedEdges": edge_count,
        "eastWestEdges": east_west_edges,
        "northSouthEdges": north_south_edges,
        "antimeridianEdges": antimeridian_edges,
        "maximumRawMismatchMetres": maximum_before,
        "maximumPostMismatchMetres": maximum_after,
        "edgePolicy": "mean-shared-edge-with-two-sample-fade",
    }

def resolve_sources(input_values: str | list[str]) -> list[Path]:
    values = input_values if isinstance(input_values, list) else [input_values]
    paths: list[Path] = []
    for value in values:
        candidate = Path(value).resolve()
        if candidate.is_dir():
            paths.extend(sorted(candidate.glob("*.tif")))
            paths.extend(sorted(candidate.glob("*.tiff")))
        else:
            paths.append(candidate)

    unique_paths: list[Path] = []
    seen_paths: set[Path] = set()
    for path in paths:
        if path not in seen_paths:
            seen_paths.add(path)
            unique_paths.append(path)
    if not unique_paths:
        raise FileNotFoundError("No source GeoTIFF files were found.")
    for path in unique_paths:
        if not path.is_file():
            raise FileNotFoundError(f"source DEM does not exist: {path}")
    return unique_paths


def validate_source_surface_types(source_paths: list[Path]) -> None:
    """Reject known DSM inputs because canopy and structures are not bare terrain."""
    manifest_names = (
        "etopo-source-manifest.json",
        "copernicus-source-manifest.json",
        "source-manifest.json",
    )
    checked: set[Path] = set()
    for source_path in source_paths:
        for manifest_name in manifest_names:
            manifest_path = source_path.parent / manifest_name
            if manifest_path in checked or not manifest_path.is_file():
                continue
            checked.add(manifest_path)
            try:
                metadata = json.loads(manifest_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                raise ValueError(
                    f"source metadata is unreadable: {manifest_path}: {exc}"
                ) from exc

            surface_type = str(metadata.get("datasetType", "")).strip().upper()
            if surface_type == "DSM":
                raise ValueError(
                    f"refusing DSM source {manifest_path.name}: DSM includes "
                    "the top reflective surface and can include vegetation, "
                    "buildings, and infrastructure. REGNARIS terrain generation "
                    "requires a verified bare-earth DTM or a documented natural "
                    "elevation source."
                )


def build_tiles(args: argparse.Namespace) -> Path:
    try:
        import numpy as np
        import rasterio
        from rasterio.enums import Resampling
        from rasterio.transform import Affine
        from rasterio.warp import reproject, transform_bounds
    except ImportError as exc:
        raise RuntimeError(
            "Missing geospatial dependencies. Install Tools/geodata/requirements.txt."
        ) from exc

    if (
        args.resolution < 17
        or args.resolution > 1025
        or (args.resolution - 1) & (args.resolution - 2)
    ):
        raise ValueError("resolution must be 2^n + 1, between 17 and 1025")
    if args.zoom_min < 0 or args.zoom_max > 30 or args.zoom_min > args.zoom_max:
        raise ValueError("zoom range must satisfy 0 <= zoom_min <= zoom_max <= 30")
    if not math.isfinite(args.vertical_unit_scale) or args.vertical_unit_scale <= 0:
        raise ValueError("vertical-unit-scale must be a positive finite number")
    if args.max_tiles < 1:
        raise ValueError("max-tiles must be positive")
    if args.threads < 1:
        raise ValueError("threads must be positive")

    source_paths = resolve_sources(args.input)
    validate_source_surface_types(source_paths)
    output_dir = Path(args.output).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    resampling = {
        "nearest": Resampling.nearest,
        "bilinear": Resampling.bilinear,
        "cubic": Resampling.cubic,
    }[args.resampling]

    with ExitStack() as stack:
        sources = [stack.enter_context(rasterio.open(path)) for path in source_paths]
        projected_source_bounds = []
        source_horizontal_crs = []

        for source in sources:
            if source.count < 1:
                raise ValueError(f"source DEM has no raster bands: {source.name}")
            if source.crs is None:
                raise ValueError(
                    f"source DEM has no CRS. Define its CRS before tiling: {source.name}"
                )

            horizontal_crs = source.crs
            source_wkt = source.crs.to_wkt().upper()
            if (
                source.crs.to_epsg() != 4326
                and (
                    "WGS 84" in source_wkt
                    or "WGS_1984" in source_wkt
                    or "WGS84" in source_wkt
                )
            ):
                # ETOPO carries a vertical datum in its compound CRS. The
                # raster values remain EGM2008 metres; only the horizontal
                # reprojection uses the WGS84 geographic component.
                horizontal_crs = rasterio.crs.CRS.from_epsg(4326)

            source_horizontal_crs.append(horizontal_crs)
            projected_source_bounds.append(
                transform_bounds(
                    horizontal_crs,
                    "EPSG:3857",
                    *source.bounds,
                    densify_pts=41,
                )
            )

        projected_bounds = (
            min(bounds[0] for bounds in projected_source_bounds),
            min(bounds[1] for bounds in projected_source_bounds),
            max(bounds[2] for bounds in projected_source_bounds),
            max(bounds[3] for bounds in projected_source_bounds),
        )
        if projected_bounds[0] >= projected_bounds[2]:
            raise ValueError(
                "source bounds cross the antimeridian or are invalid; split the source first"
            )

        zoom_ranges = []
        expected_tile_count = 0
        for zoom in range(args.zoom_min, args.zoom_max + 1):
            tile_range = mercator_bounds_to_tile_range(*projected_bounds, zoom)
            x_min, y_min, x_max, y_max = tile_range
            count = (x_max - x_min + 1) * (y_max - y_min + 1)
            expected_tile_count += count
            zoom_ranges.append((zoom, tile_range))

        if expected_tile_count > args.max_tiles:
            raise ValueError(
                f"requested coverage needs {expected_tile_count} tiles, "
                f"above --max-tiles={args.max_tiles}; narrow the zoom range or raise the limit"
            )

        tile_records = []
        tile_resolution = args.resolution

        for zoom, tile_range in zoom_ranges:
            x_min, y_min, x_max, y_max = tile_range

            for tile_y in range(y_min, y_max + 1):
                for tile_x in range(x_min, x_max + 1):
                    left, bottom, right, top = tile_bounds_mercator(
                        tile_x, tile_y, zoom
                    )
                    pixel_size = (right - left) / (tile_resolution - 1)
                    transform = Affine(
                        pixel_size, 0.0, left - (pixel_size * 0.5),
                        0.0, -pixel_size, top + (pixel_size * 0.5),
                    )

                    destination = np.full(
                        (tile_resolution, tile_resolution),
                        np.nan,
                        dtype=np.float32,
                    )

                    for source, source_crs, source_bounds in zip(
                        sources, source_horizontal_crs, projected_source_bounds
                    ):
                        source_left, source_bottom, source_right, source_top = source_bounds
                        if (
                            source_right < left or source_left > right
                            or source_top < bottom or source_bottom > top
                        ):
                            continue

                        source_samples = np.full(
                            (tile_resolution, tile_resolution),
                            np.nan,
                            dtype=np.float32,
                        )
                        reproject(
                            source=rasterio.band(source, 1),
                            destination=source_samples,
                            src_transform=source.transform,
                            src_crs=source_crs,
                            src_nodata=source.nodata,
                            dst_transform=transform,
                            dst_crs="EPSG:3857",
                            dst_nodata=np.nan,
                            resampling=resampling,
                            init_dest_nodata=True,
                            num_threads=args.threads,
                        )

                        valid = np.isfinite(source_samples)
                        if not valid.any():
                            continue

                        pixel_scale = source.scales[0] if source.scales else 1.0
                        pixel_offset = source.offsets[0] if source.offsets else 0.0
                        if pixel_scale != 1.0 or pixel_offset != 0.0:
                            source_samples[valid] = (
                                source_samples[valid] * np.float32(pixel_scale)
                                + np.float32(pixel_offset)
                            )
                        # Later valid source cells replace earlier overlap values.
                        destination[valid] = source_samples[valid]

                    if not np.isfinite(destination).any():
                        continue

                    if args.vertical_unit_scale != 1.0:
                        destination *= np.float32(args.vertical_unit_scale)

                    relative_path = (
                        Path("tiles") / str(zoom) / str(tile_x) / f"{tile_y}.rght"
                    )
                    tile_path = output_dir / relative_path
                    tile_path.parent.mkdir(parents=True, exist_ok=True)

                    minimum, maximum = write_rght_tile(
                        tile_path,
                        destination,
                        overwrite=args.overwrite,
                    )

                    tile_records.append({
                        "z": zoom,
                        "x": tile_x,
                        "y": tile_y,
                        "path": relative_path.as_posix(),
                        "formatVersion": FORMAT_VERSION,
                        "sizeBytes": tile_path.stat().st_size,
                        "crc32": HEADER.unpack(tile_path.read_bytes()[: HEADER.size])[-1],
                        "checksum": sha256_file(tile_path),
                        "minimumElevation": minimum,
                        "maximumElevation": maximum,
                    })

                    if len(tile_records) % 25 == 0:
                        print(f"Generated {len(tile_records)} valid tiles...")

    if not tile_records:
        raise RuntimeError(
            "No valid elevation tiles were produced. Check source coverage and NoData values."
        )

    edge_metrics = harmonize_shared_edges(tile_records, output_dir, blend_samples=2)
    print(
        "Shared-edge harmonization: "
        + str(edge_metrics["sharedEdges"]) + " adjacent edges; "
        + "maximum raw mismatch "
        + f'{edge_metrics["maximumRawMismatchMetres"]:.3f} m; '
        + "maximum post mismatch "
        + f'{edge_metrics["maximumPostMismatchMetres"]:.3f} m',
        flush=True,
    )

    manifest = {
        "schemaVersion": 1,
        "datasetId": args.dataset_id,
        "description": "Generated REGNARIS RGHT Web Mercator XYZ elevation tiles.",
        "sourceDataset": source_paths[0].name if len(source_paths) == 1 else "multiple GeoTIFF sources",
        "sourceDatasets": [path.name for path in source_paths],
        "datasetType": getattr(args, "dataset_type", "unspecified"),
        "sourceAttribution": getattr(args, "source_attribution", ""),
        "sourceLicense": getattr(args, "source_license", ""),
        "sourceDoi": getattr(args, "source_doi", ""),
        "sourceUrl": getattr(args, "source_url", ""),
        "coordinateReferenceSystem": "EPSG:3857",
        "tileScheme": "XYZ",
        "tileFormat": "RGHT",
        "tileFormatVersion": FORMAT_VERSION,
        "payloadCompression": "deflate",
        "elevationUnit": "metre",
        "verticalDatum": args.vertical_datum,
        "sampleEncoding": "float32",
        "tileResolution": tile_resolution,
        "sharedEdgeHarmonization": "mean-shared-edge-with-two-sample-fade",
        "sharedEdgeMetrics": edge_metrics,
        "availableZooms": sorted({record["z"] for record in tile_records}),
        "tiles": tile_records,
    }

    manifest_path = output_dir / "world-terrain.json"
    temporary_manifest = output_dir / "world-terrain.json.tmp"
    temporary_manifest.write_text(
        json.dumps(manifest, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary_manifest.replace(manifest_path)

    print(
        f"Created {len(tile_records)} compressed RGHT terrain tiles. Manifest: {manifest_path}"
    )
    return manifest_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input",
        required=True,
        action="append",
        help="Source DEM GeoTIFF. Repeat for multiple files or pass a directory.",
    )
    parser.add_argument("--output", required=True, help="Output dataset directory")
    parser.add_argument("--dataset-id", default="regnaris-world-terrain")
    parser.add_argument(
        "--dataset-type",
        choices=("DTM", "DSM", "unspecified"),
        default="unspecified",
    )
    parser.add_argument("--source-attribution", default="")
    parser.add_argument("--source-license", default="")
    parser.add_argument("--source-doi", default="")
    parser.add_argument("--source-url", default="")
    parser.add_argument(
        "--vertical-datum",
        required=True,
        help="Explicit vertical datum label for the source DEM",
    )
    parser.add_argument("--zoom-min", type=int, default=0)
    parser.add_argument("--zoom-max", type=int, default=4)
    parser.add_argument("--resolution", type=int, default=257)
    parser.add_argument("--vertical-unit-scale", type=float, default=1.0)
    parser.add_argument(
        "--resampling",
        choices=("nearest", "bilinear", "cubic"),
        default="bilinear",
    )
    parser.add_argument("--threads", type=int, default=2)
    parser.add_argument("--max-tiles", type=int, default=5000)
    parser.add_argument("--overwrite", action="store_true")
    return parser.parse_args()


def main() -> int:
    try:
        manifest = build_tiles(parse_args())
    except Exception as exc:
        print(f"Tile generation failed: {exc}", file=sys.stderr)
        return 1
    print(f"Tile generation complete. Manifest: {manifest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
