#!/usr/bin/env python3
"""Rasterize authoritative GSHHG polygon hierarchy into global XYZ land/water masks.

Mask values: 0=ocean/lake, 255=land (normalized R8 sampling yields 0.0/1.0). Polygon hierarchy is applied in order
L1 land, L2 lake, L3 island-in-lake, L4 pond, L5 Antarctica ice-front. Elevation remains sourced from
the ETOPO DTM; this dataset defines topology, not height.
"""

from __future__ import annotations

import argparse
from contextlib import ExitStack, nullcontext
import hashlib
import json
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np

from regnaris_geodata.mercator import (
    tile_bounds,
    tile_bounds_mercator,
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def prepare_indexed_layers(source: Path, work: Path) -> tuple[list[Path], list[dict]]:
    import geopandas as gpd
    from shapely import make_valid, remove_repeated_points
    from shapely.geometry import Polygon, MultiPolygon, GeometryCollection

    manifest_path = source / "gshhg-source-manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("datasetId") != "gshhg-2.3.7-full-land-water-polygons":
        raise ValueError("unrecognized GSHHG source manifest")
    if manifest.get("coordinateReferenceSystem") != "EPSG:4326":
        raise ValueError("GSHHG source must use EPSG:4326")
    if manifest.get("humanMadeLayersImported") is not False:
        raise ValueError("GSHHG source manifest does not confirm natural-only layers")

    indexed: list[Path] = []
    reports: list[dict] = []
    def polygonal_only(geometry):
        if geometry is None or geometry.is_empty:
            return None
        if isinstance(geometry, (Polygon, MultiPolygon)):
            return geometry
        if isinstance(geometry, GeometryCollection):
            parts = []
            for part in geometry.geoms:
                candidate = polygonal_only(part)
                if candidate is not None:
                    if isinstance(candidate, Polygon):
                        parts.append(candidate)
                    else:
                        parts.extend(candidate.geoms)
            return MultiPolygon(parts) if parts else None
        return None

    for level in range(1, 6):
        shapefile = source / f"GSHHS_f_L{level}.shp"
        if not shapefile.is_file():
            raise FileNotFoundError(f"missing GSHHG polygon layer: {shapefile}")
        frame = gpd.read_file(shapefile)
        if frame.crs is None or frame.crs.to_epsg() != 4326:
            raise ValueError(f"GSHHG L{level} must use EPSG:4326")
        input_count = len(frame)
        frame = frame[frame.geometry.notna() & ~frame.geometry.is_empty].copy()
        invalid_before = int((~frame.geometry.is_valid).sum())
        frame.geometry = frame.geometry.apply(make_valid)
        frame.geometry = frame.geometry.apply(lambda geom: remove_repeated_points(geom, tolerance=0.0))
        frame.geometry = frame.geometry.apply(polygonal_only)
        frame = frame[frame.geometry.notna() & ~frame.geometry.is_empty].copy()
        frame.geometry = frame.geometry.make_valid()
        invalid_after = int((~frame.geometry.is_valid).sum())
        if invalid_after:
            raise ValueError(f"GSHHG L{level} still has {invalid_after} invalid geometries after repair")
        if frame.empty:
            raise ValueError(f"GSHHG L{level} contains no polygon features after validation")
        gpkg = work / f"GSHHG_L{level}.gpkg"
        frame.to_file(gpkg, layer=f"L{level}", driver="GPKG", index=False)
        indexed.append(gpkg)
        reports.append({
            "level": level, "inputFeatures": input_count,
            "validatedFeatures": len(frame), "invalidBeforeRepair": invalid_before,
            "invalidAfterRepair": invalid_after,
            "emptyOrNonPolygonFeaturesRemoved": input_count - len(frame),
        })
    return indexed, reports

def rasterize_tile(
    indexed_layers: list[Path],
    tile_x: int,
    tile_y: int,
    zoom: int,
    resolution: int,
) -> np.ndarray:
    import fiona
    from affine import Affine
    from rasterio.features import rasterize
    from rasterio.warp import transform_geom

    west, south, east, north = tile_bounds(tile_x, tile_y, zoom)
    left, bottom, right, top = tile_bounds_mercator(tile_x, tile_y, zoom)
    pixel = (right - left) / (resolution - 1)
    transform = Affine(
        pixel, 0.0, left - pixel * 0.5,
        0.0, -pixel, top + pixel * 0.5,
    )
    shapes = []

    for level, layer_source in enumerate(indexed_layers, start=1):
        manager = (
            fiona.open(layer_source, layer=f"L{level}")
            if isinstance(layer_source, (str, Path))
            else nullcontext(layer_source)
        )
        with manager as layer:
            for feature in layer.filter(bbox=(west, south, east, north)):
                geometry = feature.get("geometry")
                if geometry is None:
                    continue
                projected = transform_geom(
                    "EPSG:4326", "EPSG:3857", geometry,
                    precision=-1,
                    antimeridian_cutting=True,
                )
                shapes.append((projected, 255 if level in (1, 3, 5) else 0))

    if not shapes:
        return np.zeros((resolution, resolution), dtype=np.uint8)
    return rasterize(
        shapes,
        out_shape=(resolution, resolution),
        fill=0,
        transform=transform,
        all_touched=False,
        dtype=np.uint8,
    )


def build(source: Path, output: Path, zoom_min: int, zoom_max: int,
          resolution: int, max_tiles: int) -> Path:
    from PIL import Image

    if not 17 <= resolution <= 1025 or ((resolution - 1) & (resolution - 2)):
        raise ValueError("resolution must be 2^n + 1 in [17, 1025]")
    if not 0 <= zoom_min <= zoom_max <= 12:
        raise ValueError("zoom range must satisfy 0 <= min <= max <= 12")
    if max_tiles < 1:
        raise ValueError("max-tiles must be positive")

    output.mkdir(parents=True, exist_ok=True)
    records = []
    with tempfile.TemporaryDirectory(prefix="regnaris-gshhg-") as temporary:
        indexed_layers, geometry_reports = prepare_indexed_layers(source, Path(temporary))
        expected_count = sum(1 << (2 * zoom) for zoom in range(zoom_min, zoom_max + 1))
        if expected_count > max_tiles:
            raise ValueError(
                f"full XYZ coverage requires {expected_count} tiles, above --max-tiles={max_tiles}"
            )

        import fiona
        with ExitStack() as stack:
            open_layers = [
                stack.enter_context(fiona.open(gpkg, layer=f"L{level}"))
                for level, gpkg in enumerate(indexed_layers, start=1)
            ]
            for zoom in range(zoom_min, zoom_max + 1):
                count = 1 << zoom
                for y in range(count):
                    for x in range(count):
                        mask = rasterize_tile(open_layers, x, y, zoom, resolution)
                        relative = Path("tiles") / str(zoom) / str(x) / f"{y}.png"
                        destination = output / relative
                        destination.parent.mkdir(parents=True, exist_ok=True)
                        Image.fromarray(mask).save(destination, format="PNG", optimize=True)
                        records.append({
                            "z": zoom, "x": x, "y": y,
                            "path": relative.as_posix(),
                            "sha256": sha256_file(destination),
                            "landPixels": int(np.count_nonzero(mask)),
                            "waterPixels": int(mask.size - np.count_nonzero(mask)),
                        })
                        if len(records) % 128 == 0:
                            print(f"GSHHG masks: {len(records)}/{expected_count}", flush=True)

    source_metadata = json.loads(
        (source / "gshhg-source-manifest.json").read_text(encoding="utf-8")
    )
    retained_license_files = []
    for filename in source_metadata.get("licenseFiles", []):
        if not isinstance(filename, str) or Path(filename).name != filename:
            raise ValueError("GSHHG license filenames must be safe local basenames")
        source_license = source / filename
        if not source_license.is_file():
            raise FileNotFoundError(f"declared GSHHG license file is missing: {filename}")
        license_directory = output / "licenses"
        license_directory.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source_license, license_directory / filename)
        retained_license_files.append(f"licenses/{filename}")
    source_metadata["licenseFilesRetainedInDerivedArtifact"] = retained_license_files
    (output / "gshhg-source-manifest.json").write_text(
        json.dumps(source_metadata, indent=2) + "\n", encoding="utf-8"
    )
    (output / "geometry-validation.json").write_text(json.dumps(geometry_reports, indent=2) + "\n", encoding="utf-8")
    manifest = {
        "schemaVersion": 1,
        "datasetId": "regnaris-gshhg-land-water-v1",
        "coordinateReferenceSystem": "EPSG:3857",
        "tileScheme": "XYZ",
        "tileFormat": "PNG-L",
        "sampleMeaning": {"0": "water", "255": "land"},
        "sampleEncoding": "UNorm8-0-water-255-land",
        "tileResolution": resolution,
        "availableZooms": list(range(zoom_min, zoom_max + 1)),
        "polygonSource": "GSHHG 2.3.7 full resolution",
        "polygonLevels": ["L1", "L2", "L3", "L4", "L5"],
        "antarcticaBoundary": "L5 ice-front; L6 grounding line intentionally not selected",
        "sourceManifest": "gshhg-source-manifest.json",
        "geometryValidation": "geometry-validation.json",
        "tiles": records,
    }
    manifest_path = output / "land-water.json"
    temporary_manifest = output / "land-water.json.tmp"
    temporary_manifest.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    temporary_manifest.replace(manifest_path)
    return manifest_path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--zoom-min", type=int, default=0)
    parser.add_argument("--zoom-max", type=int, default=6)
    parser.add_argument("--resolution", type=int, default=257)
    parser.add_argument("--max-tiles", type=int, default=6000)
    args = parser.parse_args()
    try:
        manifest = build(args.source, args.output, args.zoom_min, args.zoom_max,
                         args.resolution, args.max_tiles)
    except Exception as exc:
        print(f"Land/water polygon tiling failed: {exc}", file=sys.stderr)
        return 1
    print(f"Land/water polygon tiles complete: {manifest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
