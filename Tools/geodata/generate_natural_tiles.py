#!/usr/bin/env python3
"""Build a natural-only RGBA PNG tile pyramid from categorical land-cover rasters.

Input classes follow ESA WorldCover 2021 v200 and GLWD v2. Independent
masks are required for naturalness, forest management, bare-ground geology,
human modification, and climate-derived biomes. GLWD supplies conservative
natural water, wetland, and mangrove classes.
Unknown and unverified pixels stay transparent. The output uses the same
Web Mercator XYZ tile bounds as REGNARIS terrain, but is a separate dataset.
"""

from __future__ import annotations

import argparse
from functools import lru_cache
import hashlib
import json
import math
import sys
import shutil
import tempfile
import xml.etree.ElementTree as ET
import urllib.parse
from pathlib import Path

import numpy as np

from regnaris_geodata.mercator import (
    mercator_bounds_to_tile_range,
    tile_bounds_mercator,
)
from regnaris_geodata.natural_landcover import (
    BARE_GROUND,
    FOREST,
    GRASSLAND,
    MANGROVE,
    MOSS_LICHEN,
    NATURAL_WATER,
    SHRUBLAND,
    SNOW_ICE,
    TUNDRA,
    DESERT,
    WETLAND,
    map_worldcover_classes,
    map_glwd_classes,
    map_tundra_mask,
    map_desert_mask,
    filter_river_mask_for_natural_water,
)

CLASS_COLORS: dict[int, tuple[int, int, int, int]] = {
    int(FOREST): (43, 91, 48, 255),
    int(SHRUBLAND): (116, 128, 62, 255),
    int(GRASSLAND): (151, 158, 91, 255),
    int(BARE_GROUND): (157, 139, 111, 255),
    int(SNOW_ICE): (226, 236, 241, 255),
    int(NATURAL_WATER): (53, 111, 151, 255),
    int(WETLAND): (83, 129, 111, 255),
    int(MANGROVE): (47, 105, 83, 255),
    int(MOSS_LICHEN): (112, 132, 91, 255),
    int(TUNDRA): (151, 158, 151, 255),
    int(DESERT): (211, 176, 117, 255),
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def source_display_name(source: str | Path) -> str:
    value = str(source)
    if value.startswith("/vsicurl/"):
        value = value[len("/vsicurl/"):]
    if value.startswith("http://") or value.startswith("https://"):
        return Path(urllib.parse.urlparse(value).path).name
    return Path(value).name


def resolve_rasters(values: list[str], label: str, required: bool = False) -> list[str]:
    paths: list[str] = []
    for value in values:
        if value.startswith("http://") or value.startswith("https://"):
            paths.append("/vsicurl/" + value)
            continue

        candidate = Path(value).resolve()
        if candidate.is_dir():
            paths.extend(str(path.resolve()) for path in sorted(candidate.glob("*.tif")))
            paths.extend(str(path.resolve()) for path in sorted(candidate.glob("*.tiff")))
        elif candidate.suffix.lower() == ".json":
            try:
                source_manifest = json.loads(candidate.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                raise ValueError(f"{label} source manifest is invalid: {candidate}") from exc
            if not isinstance(source_manifest, dict) or not isinstance(
                source_manifest.get("tiles"), list
            ):
                raise ValueError(f"{label} source manifest has no tile list: {candidate}")

            for tile in source_manifest["tiles"]:
                if not isinstance(tile, dict):
                    raise ValueError(f"{label} source manifest contains an invalid tile")
                remote_url = tile.get("url")
                if isinstance(remote_url, str) and remote_url.startswith("https://"):
                    paths.append("/vsicurl/" + remote_url)
                    continue

                relative_path = tile.get("path")
                if not isinstance(relative_path, str):
                    raise ValueError(f"{label} source manifest tile has no URL or path")
                relative = Path(relative_path)
                if relative.is_absolute() or ".." in relative.parts:
                    raise ValueError(f"{label} source manifest contains an unsafe path")
                local_path = (candidate.parent / relative).resolve()
                if candidate.parent.resolve() not in local_path.parents:
                    raise ValueError(f"{label} source manifest path escapes its directory")
                paths.append(str(local_path))
        else:
            paths.append(str(candidate))

    unique = list(dict.fromkeys(paths))
    for path in unique:
        if path.startswith("/vsicurl/"):
            continue
        if not Path(path).is_file():
            raise FileNotFoundError(f"{label} raster does not exist: {path}")
    if required and not unique:
        raise FileNotFoundError(f"at least one {label} GeoTIFF is required")
    return unique


def rgba_from_classes(classes: np.ndarray) -> np.ndarray:
    rgba = np.zeros((*classes.shape, 4), dtype=np.uint8)
    for class_id, color in CLASS_COLORS.items():
        rgba[classes == class_id] = color
    return rgba


def write_png(path: Path, rgba: np.ndarray) -> None:
    try:
        import rasterio
        from rasterio.io import MemoryFile
    except ImportError as exc:
        raise RuntimeError("Install Tools/geodata/requirements.txt") from exc

    if rgba.dtype != np.uint8 or rgba.ndim != 3 or rgba.shape[2] != 4:
        raise ValueError("PNG tile must be an HxWx4 uint8 array")
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with MemoryFile() as memory:
        with memory.open(
            driver="PNG",
            width=rgba.shape[1],
            height=rgba.shape[0],
            count=4,
            dtype="uint8",
        ) as dataset:
            for band in range(4):
                dataset.write(rgba[:, :, band], band + 1)
        temporary.write_bytes(memory.read())
    temporary.replace(path)


def build_mosaic_vrt(source_paths: list[str | Path], vrt_path: Path) -> Path:
    """Create a lazy GDAL VRT using bounded parallel metadata inspection."""
    from concurrent.futures import ThreadPoolExecutor, as_completed

    import rasterio

    if not source_paths:
        raise ValueError("cannot build a mosaic from an empty source list")

    def inspect_source(index: int, path: str | Path) -> tuple[int, dict]:
        source_reference = (
            str(path) if str(path).startswith("/vsicurl/")
            else str(Path(path).resolve())
        )
        with rasterio.open(source_reference) as dataset:
            if dataset.count < 1 or dataset.crs is None:
                raise ValueError(f"mosaic source has no band or CRS: {path}")
            if dataset.dtypes[0] not in ("uint8", "float32"):
                raise ValueError(f"source must be uint8 or float32: {path}")
            transform = dataset.transform
            if (
                abs(transform.b) > 1e-12
                or abs(transform.d) > 1e-12
                or transform.a <= 0
                or transform.e >= 0
            ):
                raise ValueError(f"mosaic sources must be north-up rasters: {path}")

            block_y, block_x = dataset.block_shapes[0]
            return index, {
                "path": source_reference,
                "width": dataset.width,
                "height": dataset.height,
                "bounds": dataset.bounds,
                "block_x": block_x,
                "block_y": block_y,
                "crs": dataset.crs,
                "pixel_width": transform.a,
                "pixel_height": abs(transform.e),
                "nodata": dataset.nodata,
                "dtype": dataset.dtypes[0],
            }

    # WorldCover can contain more than 2,600 remote COGs. Opening their
    # headers serially caused the runner to spend many minutes before tile
    # generation even began. A bounded pool speeds up metadata discovery
    # without downloading raster payloads or exhausting file descriptors.
    worker_count = min(12, len(source_paths))
    print(
        f"Inspecting {len(source_paths)} mosaic sources "
        f"with {worker_count} metadata workers",
        flush=True,
    )
    indexed_metadata: list[dict | None] = [None] * len(source_paths)
    with ThreadPoolExecutor(max_workers=worker_count) as executor:
        futures = [
            executor.submit(inspect_source, index, path)
            for index, path in enumerate(source_paths)
        ]
        for completed, future in enumerate(as_completed(futures), start=1):
            index, item = future.result()
            indexed_metadata[index] = item
            if completed % 100 == 0 or completed == len(futures):
                print(
                    f"Inspected {completed}/{len(futures)} mosaic source headers",
                    flush=True,
                )

    metadata = [item for item in indexed_metadata if item is not None]
    if len(metadata) != len(source_paths):
        raise RuntimeError("mosaic source metadata inspection was incomplete")

    first = metadata[0]
    first_crs = first["crs"]
    pixel_width = first["pixel_width"]
    pixel_height = first["pixel_height"]
    nodata = first["nodata"]
    raster_dtype = first["dtype"]

    for item in metadata[1:]:
        if item["crs"] != first_crs:
            raise ValueError("all rasters in a mosaic must use the same CRS")
        if item["dtype"] != raster_dtype:
            raise ValueError("all rasters in a mosaic must use the same data type")
        if not math.isclose(
            item["pixel_width"], pixel_width, rel_tol=1e-9, abs_tol=1e-12
        ):
            raise ValueError("all rasters in a mosaic must use the same pixel width")
        if not math.isclose(
            item["pixel_height"], pixel_height, rel_tol=1e-9, abs_tol=1e-12
        ):
            raise ValueError("all rasters in a mosaic must use the same pixel height")
        if item["nodata"] != nodata:
            raise ValueError("all rasters in a mosaic must use the same NoData value")

    left = min(item["bounds"].left for item in metadata)
    bottom = min(item["bounds"].bottom for item in metadata)
    right = max(item["bounds"].right for item in metadata)
    top = max(item["bounds"].top for item in metadata)
    width_float = (right - left) / pixel_width
    height_float = (top - bottom) / pixel_height
    width = int(round(width_float))
    height = int(round(height_float))
    if width < 1 or height < 1 or not math.isclose(width_float, width, abs_tol=0.01):
        raise ValueError("mosaic horizontal bounds do not align to source pixels")
    if not math.isclose(height_float, height, abs_tol=0.01):
        raise ValueError("mosaic vertical bounds do not align to source pixels")

    root = ET.Element("VRTDataset", rasterXSize=str(width), rasterYSize=str(height))
    ET.SubElement(root, "SRS").text = first_crs.to_wkt()
    ET.SubElement(root, "GeoTransform").text = (
        f"{left}, {pixel_width}, 0, {top}, 0, {-pixel_height}"
    )
    band = ET.SubElement(
        root,
        "VRTRasterBand",
        dataType={"uint8": "Byte", "float32": "Float32"}[raster_dtype],
        band="1",
        subClass="VRTSourcedRasterBand",
    )
    if nodata is not None:
        ET.SubElement(band, "NoDataValue").text = str(nodata)

    for item in metadata:
        source_bounds = item["bounds"]
        x_offset_float = (source_bounds.left - left) / pixel_width
        y_offset_float = (top - source_bounds.top) / pixel_height
        x_offset = int(round(x_offset_float))
        y_offset = int(round(y_offset_float))
        if not math.isclose(x_offset_float, x_offset, abs_tol=0.01):
            raise ValueError(f"source tile is not pixel-aligned in mosaic: {item['path']}")
        if not math.isclose(y_offset_float, y_offset, abs_tol=0.01):
            raise ValueError(f"source tile is not pixel-aligned in mosaic: {item['path']}")
        source = ET.SubElement(band, "SimpleSource")
        ET.SubElement(source, "SourceFilename", relativeToVRT="0").text = str(item["path"])
        ET.SubElement(source, "SourceBand").text = "1"
        ET.SubElement(
            source,
            "SourceProperties",
            RasterXSize=str(item["width"]),
            RasterYSize=str(item["height"]),
            DataType={"uint8": "Byte", "float32": "Float32"}[raster_dtype],
            BlockXSize=str(item["block_x"]),
            BlockYSize=str(item["block_y"]),
        )
        ET.SubElement(
            source,
            "SrcRect",
            xOff="0",
            yOff="0",
            xSize=str(item["width"]),
            ySize=str(item["height"]),
        )
        ET.SubElement(
            source,
            "DstRect",
            xOff=str(x_offset),
            yOff=str(y_offset),
            xSize=str(item["width"]),
            ySize=str(item["height"]),
        )
        if nodata is not None:
            ET.SubElement(source, "NODATA").text = str(nodata)

    vrt_path.parent.mkdir(parents=True, exist_ok=True)
    tree = ET.ElementTree(root)
    tree.write(vrt_path, encoding="utf-8", xml_declaration=True)
    print(f"Created VRT mosaic: {len(metadata)} sources, {width}x{height}", flush=True)
    return vrt_path


@lru_cache(maxsize=2)
def _load_vrt_source_index(source_vrt: str):
    root = ET.parse(source_vrt).getroot()
    geotransform_text = root.findtext("GeoTransform")
    if not geotransform_text:
        raise ValueError(f"source VRT has no geotransform: {source_vrt}")

    transform = [float(value.strip()) for value in geotransform_text.split(",")]
    if len(transform) != 6 or transform[2] != 0 or transform[4] != 0:
        raise ValueError(f"source VRT has an unsupported geotransform: {source_vrt}")

    origin_x, pixel_width, _, origin_y, _, pixel_height = transform
    band = root.find("VRTRasterBand")
    if band is None:
        raise ValueError(f"source VRT has no raster band: {source_vrt}")

    indexed_sources = []
    for source in band.findall("SimpleSource"):
        destination = source.find("DstRect")
        if destination is None:
            continue
        x_offset = float(destination.attrib["xOff"])
        y_offset = float(destination.attrib["yOff"])
        width = float(destination.attrib["xSize"])
        height = float(destination.attrib["ySize"])
        source_left = origin_x + x_offset * pixel_width
        source_right = source_left + width * pixel_width
        source_top = origin_y + y_offset * pixel_height
        source_bottom = source_top + height * pixel_height
        indexed_sources.append((
            source,
            source_left,
            source_bottom,
            source_right,
            source_top,
        ))
    return root, band, indexed_sources


def subset_mosaic_vrt(
    source_vrt: Path,
    vrt_path: Path,
    bounds: tuple[float, float, float, float],
) -> tuple[Path | None, int]:
    """Write a tile-local VRT containing only source COGs intersecting bounds.

    The source VRT is a metadata-only index for the full collection. Its XML
    and source bounds are indexed once and reused for every tile. Bounds are
    expressed in the source VRT CRS.
    """
    root, band, indexed_sources = _load_vrt_source_index(str(source_vrt.resolve()))
    tile_left, tile_bottom, tile_right, tile_top = map(float, bounds)
    selected = [
        source
        for source, source_left, source_bottom, source_right, source_top
        in indexed_sources
        if not (
            source_right <= tile_left
            or source_left >= tile_right
            or source_top <= tile_bottom
            or source_bottom >= tile_top
        )
    ]

    if not selected:
        return None, 0

    selected_ids = {id(source) for source in selected}
    subset_root = ET.Element(root.tag, root.attrib)
    for child in root:
        if child is not band:
            subset_root.append(ET.fromstring(ET.tostring(child)))
            continue

        subset_band = ET.Element(child.tag, child.attrib)
        for band_child in child:
            if band_child.tag != "SimpleSource" or id(band_child) in selected_ids:
                subset_band.append(ET.fromstring(ET.tostring(band_child)))
        subset_root.append(subset_band)

    vrt_path.parent.mkdir(parents=True, exist_ok=True)
    ET.ElementTree(subset_root).write(
        vrt_path,
        encoding="utf-8",
        xml_declaration=True,
    )
    return vrt_path, len(selected)


class RiverRasterizer:
    """Keep vector datasets open and rasterize only spatially filtered reaches."""

    def __init__(self, source_paths: list[Path]):
        try:
            import fiona
        except ImportError as exc:
            raise RuntimeError(
                "River vector processing requires Fiona. Install geodata requirements."
            ) from exc

        self.collections = []
        try:
            for path in source_paths:
                if path.is_dir() and path.suffix.lower() == ".gdb":
                    layers = fiona.listlayers(str(path))
                    if not layers:
                        raise ValueError(f"river geodatabase has no layers: {path}")
                    collection = fiona.open(str(path), layer=layers[0])
                else:
                    collection = fiona.open(str(path))
                self.collections.append(collection)
        except Exception:
            self.close()
            raise

    def rasterize(
        self,
        bounds: tuple[float, float, float, float],
        transform,
        shape: tuple[int, int],
        min_strahler_order: int = 1,
    ) -> np.ndarray:
        from rasterio.crs import CRS
        from rasterio.features import rasterize
        from rasterio.transform import from_bounds
        from rasterio.warp import reproject, transform_bounds
        from rasterio.enums import Resampling

        west, south, east, north = bounds
        output = np.zeros(shape, dtype=np.uint8)

        for collection in self.collections:
            source_crs = collection.crs_wkt or collection.crs
            if not source_crs:
                raise ValueError("river vector source has no CRS")

            source_bounds = transform_bounds(
                "EPSG:3857",
                source_crs,
                west,
                south,
                east,
                north,
                densify_pts=21,
            )
            source_west, source_south, source_east, source_north = source_bounds
            if source_east <= source_west or source_north <= source_south:
                continue

            source_height, target_width = shape
            source_width = target_width
            if CRS.from_user_input(source_crs).is_geographic:
                angular_ratio = (
                    (source_east - source_west) /
                    (source_north - source_south)
                )
                source_width = max(
                    target_width,
                    int(math.ceil(source_height * angular_ratio)),
                )

            source_shape = (source_height, source_width)
            source_transform = from_bounds(
                source_west,
                source_south,
                source_east,
                source_north,
                source_width,
                source_height,
            )
            source_mask = np.zeros(source_shape, dtype=np.uint8)
            batch: list[dict] = []

            def flush_batch() -> None:
                if not batch:
                    return
                source_mask[:] |= rasterize(
                    ((geometry, 1) for geometry in batch),
                    out_shape=source_shape,
                    transform=source_transform,
                    fill=0,
                    all_touched=True,
                    dtype="uint8",
                )
                batch.clear()

            filter_options = {"bbox": source_bounds}
            schema_properties = collection.schema.get("properties", {})
            order_field = next(
                (
                    name for name in schema_properties
                    if name.upper() == "ORD_STRA"
                ),
                None,
            )
            if min_strahler_order > 1 and order_field:
                filter_options["where"] = (
                    f'"{order_field}" >= {int(min_strahler_order)}'
                )

            for feature in collection.filter(**filter_options):
                properties = feature.get("properties") or {}
                order = next(
                    (
                        value for name, value in properties.items()
                        if name.upper() == "ORD_STRA"
                    ),
                    1,
                )
                if order is None or int(order) < min_strahler_order:
                    continue
                geometry = feature.get("geometry")
                if geometry is None:
                    continue
                batch.append(geometry)
                if len(batch) >= 8192:
                    flush_batch()

            flush_batch()
            if not np.any(source_mask):
                continue

            warped = np.zeros(shape, dtype=np.uint8)
            reproject(
                source=source_mask,
                destination=warped,
                src_transform=source_transform,
                src_crs=source_crs,
                src_nodata=0,
                dst_transform=transform,
                dst_crs="EPSG:3857",
                dst_nodata=0,
                resampling=Resampling.max,
                init_dest_nodata=True,
                warp_mem_limit=64,
                num_threads=1,
            )
            output |= warped

        return output

    def close(self) -> None:
        for collection in self.collections:
            collection.close()
        self.collections.clear()


def rasterize_river_sources(
    source_paths: list[Path],
    bounds: tuple[float, float, float, float],
    transform,
    shape: tuple[int, int],
) -> np.ndarray:
    """Convenience wrapper for a one-off HydroRIVERS tile."""
    if not source_paths:
        return np.zeros(shape, dtype=np.uint8)
    rasterizer = RiverRasterizer(source_paths)
    try:
        return rasterizer.rasterize(bounds, transform, shape)
    finally:
        rasterizer.close()


def build_tiles(args: argparse.Namespace) -> Path:
    try:
        import rasterio
        from rasterio.enums import Resampling
        from rasterio.transform import Affine
        from rasterio.warp import reproject
    except ImportError as exc:
        raise RuntimeError("Install Tools/geodata/requirements.txt") from exc

    if args.resolution < 17 or args.resolution > 513 or (
        (args.resolution - 1) & (args.resolution - 2)
    ):
        raise ValueError("resolution must be 2^n + 1, between 17 and 513")
    if args.zoom_min < 0 or args.zoom_max > 14 or args.zoom_min > args.zoom_max:
        raise ValueError("zoom range must satisfy 0 <= zoom_min <= zoom_max <= 14")
    if args.max_tiles < 1:
        raise ValueError("max-tiles must be positive")
    if args.river_min_zoom < 0 or args.river_min_zoom > 14:
        raise ValueError("river-min-zoom must be between 0 and 14")
    if getattr(args, "worldcover_min_zoom", 0) < 0 or getattr(args, "worldcover_min_zoom", 0) > 14:
        raise ValueError("worldcover-min-zoom must be between 0 and 14")

    worldcover_paths = resolve_rasters(args.worldcover, "WorldCover")
    natural_paths = resolve_rasters(args.naturalness, "naturalness")
    bare_ground_paths = resolve_rasters(args.bare_ground_mask, "bare-ground mask")
    forest_management_paths = resolve_rasters(args.forest_management, "forest management")
    hydro_paths = resolve_rasters(args.hydrography, "hydrography")
    wetland_paths = resolve_rasters(args.wetlands, "wetlands")
    snow_paths = resolve_rasters(args.snow_mask, "snow mask")
    glwd_paths = resolve_rasters(args.glwd, "GLWD")
    climate_paths = resolve_rasters(args.climate, "Köppen-Geiger climate")
    human_modification_paths = resolve_rasters(
        args.human_modification,
        "global human modification",
    )
    river_paths = [Path(value).resolve() for value in args.rivers]
    for path in river_paths:
        if not path.exists():
            raise FileNotFoundError(f"river vector source does not exist: {path}")
    if not worldcover_paths and not river_paths and not glwd_paths:
        raise ValueError("at least one WorldCover, GLWD, or HydroRIVERS source is required")

    if river_paths and not glwd_paths:
        raise ValueError(
            "HydroRIVERS requires a GLWD v2 mask to exclude reservoirs and uncertain water classes"
        )

    # Build lazy VRT mosaics. This keeps thousands of global source tiles
    # from exhausting file handles or memory during a world build.
    vrt_directory = Path(tempfile.mkdtemp(prefix="regnaris-natural-vrt-"))
    source_paths_by_name = {
        "worldcover": worldcover_paths,
        "naturalness": natural_paths,
        "bare_ground": bare_ground_paths,
        "forest_management": forest_management_paths,
        "hydrography": hydro_paths,
        "wetlands": wetland_paths,
        "snow": snow_paths,
        "glwd": glwd_paths,
        "climate": climate_paths,
        "human_modification": human_modification_paths,
    }
    vrt_paths = {}

    # The masks are explicit inputs. Without them, the mapper keeps vegetation,
    # water and wetland transparent unless independently verified; observed WorldCover snow is retained.
    sources = {}
    river_rasterizer = None
    try:
        if river_paths:
            river_rasterizer = RiverRasterizer(river_paths)

        with rasterio.Env(
            GDAL_MAX_DATASET_POOL_SIZE="128",
            GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",
            GDAL_HTTP_MULTIRANGE="YES",
            GDAL_HTTP_MERGE_CONSECUTIVE_RANGES="YES",
            CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif,.TIF",
            GDAL_CACHEMAX=128,\n            GDAL_HTTP_MAX_RETRY=5,\n            GDAL_HTTP_RETRY_DELAY=2,\n            GDAL_HTTP_TIMEOUT=60,\n            GDAL_HTTP_CONNECTTIMEOUT=30,
        ):
            vrt_paths = {
                name: build_mosaic_vrt(paths, vrt_directory / f"{name}.vrt")
                for name, paths in source_paths_by_name.items()
                if paths
            }
            sources = {
                name: rasterio.open(path)
                for name, path in vrt_paths.items()
            }
            worldcover = [sources["worldcover"]] if "worldcover" in sources else []
            natural = [sources["naturalness"]] if "naturalness" in sources else []
            bare_ground = [sources["bare_ground"]] if "bare_ground" in sources else []
            forest_management = (
                [sources["forest_management"]]
                if "forest_management" in sources else []
            )
            hydro = [sources["hydrography"]] if "hydrography" in sources else []
            wetlands = [sources["wetlands"]] if "wetlands" in sources else []
            snow = [sources["snow"]] if "snow" in sources else []
            glwd = [sources["glwd"]] if "glwd" in sources else []
            climate = [sources["climate"]] if "climate" in sources else []
            human_modification = (
                [sources["human_modification"]]
                if "human_modification" in sources else []
            )

            for dataset in sources.values():
                if dataset.crs is None:
                    raise ValueError(f"raster has no CRS: {dataset.name}")
                if dataset.count < 1:
                    raise ValueError(f"raster has no bands: {dataset.name}")

            # Use the union of every independent source extent. WorldCover
            # excludes Antarctica, while other natural sources can extend farther.
            from rasterio.crs import CRS
            from rasterio.warp import transform_bounds

            projected_sources = []
            max_mercator_latitude = 85.0511287798066

            def append_projected_bounds(source_crs, source_bounds):
                crs = CRS.from_user_input(source_crs)
                left, bottom, right, top = map(float, source_bounds)
                if crs.is_geographic:
                    bottom = max(bottom, -max_mercator_latitude)
                    top = min(top, max_mercator_latitude)
                if right < left or top < bottom:
                    return
                bounds = transform_bounds(
                    crs,
                    "EPSG:3857",
                    left,
                    bottom,
                    right,
                    top,
                    densify_pts=41,
                )
                if np.all(np.isfinite(bounds)):
                    left, bottom, right, top = bounds
                    if right <= left or top <= bottom:
                        bounds = (
                            min(left, right) - 1.0,
                            min(bottom, top) - 1.0,
                            max(left, right) + 1.0,
                            max(bottom, top) + 1.0,
                        )
                    projected_sources.append(bounds)

            for group in (
                worldcover,
                natural,
                bare_ground,
                forest_management,
                hydro,
                wetlands,
                snow,
                glwd,
                climate,
                human_modification,
            ):
                for dataset in group:
                    append_projected_bounds(dataset.crs, dataset.bounds)

            if river_rasterizer is not None:
                for collection in river_rasterizer.collections:
                    append_projected_bounds(
                        collection.crs_wkt or collection.crs,
                        collection.bounds,
                    )

            if not projected_sources:
                raise ValueError("no valid geographic source bounds are available")

            projected = (
                min(item[0] for item in projected_sources),
                min(item[1] for item in projected_sources),
                max(item[2] for item in projected_sources),
                max(item[3] for item in projected_sources),
            )
            if projected[2] <= projected[0] or projected[3] <= projected[1]:
                left, bottom, right, top = projected
                projected = (
                    min(left, right) - 1.0,
                    min(bottom, top) - 1.0,
                    max(left, right) + 1.0,
                    max(bottom, top) + 1.0,
                )

            zoom_ranges = []
            tile_count = 0
            for zoom in range(args.zoom_min, args.zoom_max + 1):
                tile_range = mercator_bounds_to_tile_range(*projected, zoom)
                x0, y0, x1, y1 = tile_range
                tile_count += (x1 - x0 + 1) * (y1 - y0 + 1)
                zoom_ranges.append((zoom, tile_range))
            if tile_count > args.max_tiles:
                raise ValueError(
                    f"coverage needs {tile_count} tiles, above --max-tiles={args.max_tiles}"
                )

            output = Path(args.output).resolve()
            output.mkdir(parents=True, exist_ok=True)
            source_manifest_directory = output / "source-manifests"
            source_manifests: dict[str, list[dict[str, object]]] = {}

            def preserve_source_manifest(label: str, manifest_source: Path) -> None:
                if not manifest_source.is_file():
                    return
                source_manifest_directory.mkdir(parents=True, exist_ok=True)
                destination_name = f"{label}-{manifest_source.name}"
                destination = source_manifest_directory / destination_name
                shutil.copy2(manifest_source, destination)
                source_manifests.setdefault(label, []).append({
                    "path": (Path("source-manifests") / destination_name).as_posix(),
                    "sha256": sha256_file(destination),
                    "provenanceOnly": True,
                })

            manifest_inputs = {
                "worldcover": args.worldcover,
                "naturalness": args.naturalness,
                "bareGround": args.bare_ground_mask,
                "forestManagement": args.forest_management,
                "hydrography": args.hydrography,
                "wetlands": args.wetlands,
                "snow": args.snow_mask,
                "glwd": args.glwd,
                "climate": args.climate,
                "humanModification": args.human_modification,
            }
            for label, values in manifest_inputs.items():
                for value in values:
                    candidate = Path(value)
                    if candidate.is_file() and candidate.suffix.lower() == ".json":
                        preserve_source_manifest(label, candidate)
            for river_path in river_paths:
                if river_path.is_dir() and river_path.suffix.lower() == ".gdb":
                    preserve_source_manifest(
                        "rivers",
                        river_path.parent.parent / "hydrorivers-source-manifest.json",
                    )

            records: list[dict[str, object]] = []
            processed_tiles = 0
            resolution = args.resolution
            transform_resampling = Resampling.nearest

            for zoom, (x0, y0, x1, y1) in zoom_ranges:
                for y in range(y0, y1 + 1):
                    for x in range(x0, x1 + 1):
                        processed_tiles += 1
                        if processed_tiles == 1 or processed_tiles % 10 == 0:
                            print(
                                f"Starting tile {processed_tiles}/{tile_count} "
                                f"(z={zoom}, x={x}, y={y}); "
                                f"wrote {len(records)} natural tiles",
                                flush=True,
                            )
                        left, bottom, right, top = tile_bounds_mercator(x, y, zoom)
                        pixel = (right - left) / (resolution - 1)
                        transform = Affine(
                            pixel, 0, left - pixel * 0.5,
                            0, -pixel, top + pixel * 0.5,
                        )
                        shape = (resolution, resolution)

                        def warp_group(group: list, dtype, fill, resampling=None, label="source"):
                            merged = np.full(shape, fill, dtype=dtype)
                            for dataset in group:
                                tile = np.full(shape, fill, dtype=dtype)
                                try:
                                    reproject(
                                        source=rasterio.band(dataset, 1),
                                        destination=tile,
                                        src_transform=dataset.transform,
                                        src_crs=dataset.crs,
                                        src_nodata=dataset.nodata,
                                        dst_transform=transform,
                                        dst_crs="EPSG:3857",
                                        dst_nodata=fill,
                                        resampling=(
                                            transform_resampling
                                            if resampling is None else resampling
                                        ),
                                        init_dest_nodata=True,
                                        warp_mem_limit=64,
                                        num_threads=1,
                                    )
                                except Exception as exc:
                                    raise RuntimeError(
                                        f"{label} GDAL warp failed for XYZ "
                                        f"{zoom}/{x}/{y}; source={dataset.name}; "
                                        f"source_crs={dataset.crs}; "
                                        f"source_bounds={dataset.bounds}; "
                                        f"destination_bounds={(left, bottom, right, top)}; "
                                        f"cause={type(exc).__name__}: {exc}"
                                    ) from exc
                                valid = (
                                    np.isfinite(tile)
                                    if np.issubdtype(tile.dtype, np.floating) and np.isnan(fill)
                                    else tile != fill
                                )
                                merged[valid] = tile[valid]
                            return merged

                        # Global zooms 0-3 have output pixels far larger than the 10 m source
                        # resolution. Keep those overviews on verified GLWD data;
                        # at zoom 4+, use a tile-local VRT containing only COGs
                        # intersecting this tile rather than warping the global
                        # 2,651-source mosaic on every request.
                        source_classes = np.zeros(shape, dtype=np.uint8)
                        if (
                            worldcover
                            and zoom >= getattr(args, "worldcover_min_zoom", 0)
                        ):
                            worldcover_bounds = transform_bounds(
                                "EPSG:3857",
                                worldcover[0].crs,
                                left,
                                bottom,
                                right,
                                top,
                                densify_pts=21,
                            )
                            subset_path, subset_count = subset_mosaic_vrt(
                                vrt_paths["worldcover"],
                                vrt_directory / "worldcover-subsets" /
                                str(zoom) / str(x) / f"{y}.vrt",
                                worldcover_bounds,
                            )
                            if subset_path is not None:
                                if processed_tiles == 1 or processed_tiles % 25 == 0:
                                    print(
                                        f"WorldCover XYZ {zoom}/{x}/{y}: "
                                        f"{subset_count} intersecting COG sources",
                                        flush=True,
                                    )
                                with rasterio.open(subset_path) as tile_worldcover:
                                    source_classes = warp_group(
                                        [tile_worldcover],
                                        np.uint8,
                                        0,
                                        label=f"WorldCover ({subset_count} COGs)",
                                    )
                        glwd_classes = (
                            warp_group(glwd, np.uint8, 0, label="GLWD")
                            if glwd else None
                        )
                        river_mask = np.zeros(shape, dtype=bool)
                        if river_paths and zoom >= args.river_min_zoom:
                            min_strahler_order = {
                                4: 6,
                                5: 5,
                            }.get(zoom, 4)
                            try:
                                river_mask = river_rasterizer.rasterize(
                                    (left, bottom, right, top),
                                    transform,
                                    shape,
                                    min_strahler_order=min_strahler_order,
                                ) > 0
                            except Exception as exc:
                                raise RuntimeError(
                                    f"HydroRIVERS rasterization failed for XYZ "
                                    f"{zoom}/{x}/{y}; bounds={(left, bottom, right, top)}; "
                                    f"minimum_order={min_strahler_order}; "
                                    f"cause={type(exc).__name__}: {exc}"
                                ) from exc

                        has_glwd_features = (
                            glwd_classes is not None and np.any(glwd_classes)
                        )
                        if (
                            not np.any(source_classes)
                            and not has_glwd_features
                            and not river_mask.any()
                        ):
                            continue

                        has_shrub_grass_or_mangrove = bool(
                            np.any(np.isin(source_classes, (20, 30, 95)))
                        )
                        has_bare_ground = bool(np.any(source_classes == 60))
                        has_tree_cover = bool(np.any(source_classes == 10))
                        has_permanent_water = bool(np.any(source_classes == 80))
                        has_wetlands = bool(np.any(source_classes == 90))
                        has_snow_ice = bool(np.any(source_classes == 70))
                        has_moss_lichen = bool(np.any(source_classes == 100))
                        has_naturalness_candidates = bool(
                            np.any(np.isin(source_classes, (10, 20, 30, 60, 95)))
                        )

                        natural_mask = (
                            warp_group(natural, np.uint8, 0, label="naturalness") > 0
                            if natural and (has_tree_cover or has_shrub_grass_or_mangrove) else None
                        )
                        bare_ground_mask = (
                            warp_group(bare_ground, np.uint8, 0, label="bare-ground") > 0
                            if bare_ground and has_bare_ground else None
                        )
                        human_modification_score = (
                            warp_group(
                                human_modification,
                                np.float32,
                                np.nan,
                                Resampling.average,
                                label="human-modification",
                            )
                            if human_modification and has_naturalness_candidates
                            else None
                        )
                        no_detected_human_modification = None
                        if human_modification_score is not None:
                            no_detected_human_modification = (
                                np.isfinite(human_modification_score)
                                & (human_modification_score == 0.0)
                            )
                            if natural_mask is None:
                                natural_mask = no_detected_human_modification
                            else:
                                natural_mask |= no_detected_human_modification
                            if has_bare_ground:
                                if bare_ground_mask is None:
                                    bare_ground_mask = no_detected_human_modification
                                else:
                                    bare_ground_mask |= no_detected_human_modification
                        forest_management_mask = (
                            warp_group(forest_management, np.uint8, 0, label="forest-management") == 11
                            if forest_management and has_tree_cover else None
                        )
                        hydro_mask = (
                            warp_group(hydro, np.uint8, 0, label="hydrography") > 0
                            if hydro and has_permanent_water
                            else np.zeros(shape, dtype=bool)
                        )
                        if river_paths:
                            hydro_mask |= river_mask
                        if not hydro and not river_paths:
                            hydro_mask = None
                        wetland_mask = (
                            warp_group(wetlands, np.uint8, 0, label="wetlands") > 0
                            if wetlands and has_wetlands else None
                        )
                        snow_mask = (
                            warp_group(snow, np.uint8, 0, label="snow") > 0
                            if snow and has_snow_ice else None
                        )
                        climate_classes = (
                            warp_group(climate, np.uint8, 0, label="climate")
                            if climate and (has_moss_lichen or has_bare_ground) else None
                        )
                        classes = map_worldcover_classes(
                            source_classes,
                            naturalness_mask=natural_mask,
                            bare_ground_mask=bare_ground_mask,
                            forest_management_mask=forest_management_mask,
                            hydrography_mask=hydro_mask,
                            wetland_mask=wetland_mask,
                            climate_snow_mask=snow_mask,
                        )
                        river_mask = filter_river_mask_for_natural_water(
                            river_mask,
                            glwd_classes,
                        )
                        if river_mask.any():
                            classes[river_mask] = NATURAL_WATER
                        tundra_mask = map_tundra_mask(
                            source_classes,
                            climate_classes,
                        )
                        classes[tundra_mask] = TUNDRA
                        desert_mask = map_desert_mask(
                            source_classes,
                            climate_classes,
                            no_detected_human_modification,
                        )
                        classes[desert_mask] = DESERT
                        if glwd_classes is not None:
                            water_classes, wetland_classes, mangrove_classes = (
                                map_glwd_classes(glwd_classes)
                            )
                            classes[water_classes] = NATURAL_WATER
                            classes[wetland_classes] = WETLAND
                            classes[mangrove_classes] = MANGROVE
                        if not np.any(classes):
                            continue

                        relative = Path("tiles") / str(zoom) / str(x) / f"{y}.png"
                        path = output / relative
                        rgba = rgba_from_classes(classes)
                        write_png(path, rgba)
                        records.append({
                            "z": zoom,
                            "x": x,
                            "y": y,
                            "path": relative.as_posix(),
                            "checksum": sha256_file(path),
                            "width": resolution,
                            "height": resolution,
                            "classCounts": {
                                str(int(class_id)): int(np.count_nonzero(classes == class_id))
                                for class_id in np.unique(classes)
                                if class_id != 0
                            },
                        })
                        if len(records) % 100 == 0:
                            print(f"Generated {len(records)} natural land-cover tiles")

    finally:
        for dataset in sources.values():
            dataset.close()
        if river_rasterizer is not None:
            river_rasterizer.close()
        shutil.rmtree(vrt_directory, ignore_errors=True)

    if not records:
        raise RuntimeError(
            "No natural land-cover tiles were produced. Check source coverage and masks."
        )

    source_datasets: list[str] = []
    source_dois: list[str] = []
    source_licenses: list[str] = []
    source_license_urls: list[str] = []
    source_attributions: list[str] = []
    source_years: dict[str, int] = {}

    if worldcover_paths:
        source_datasets.append("ESA WorldCover 2021 v200")
        source_dois.append("10.5281/zenodo.7254221")
        source_licenses.append("CC BY 4.0 (ESA WorldCover)")
        source_license_urls.append("https://creativecommons.org/licenses/by/4.0/")
        source_attributions.append(
            "© ESA WorldCover project 2021 / Contains modified Copernicus "
            "Sentinel data (2021) processed by ESA WorldCover consortium"
        )
        source_years["worldcover"] = 2021

    if forest_management_paths:
        source_datasets.append(
            "Global Forest Management Type Map at 100m Resolution for 2020"
        )
        source_dois.append("10.5281/zenodo.20396072")
        source_licenses.append("CC BY 4.0 (Global Forest Management)")
        source_license_urls.append("https://creativecommons.org/licenses/by/4.0/")
        source_attributions.append(
            "De Keersmaecker, W., Zanaga, D., Van De Kerchove, R., Fritz, S., "
            "Schepaschenko, D., Duerauer, M., Yashchun, O., Romanchuk, Z., See, L., "
            "Lesiv, M., Carter, S., and Goldman, E. (2026). Global Forest Management "
            "Type Map at 100m Resolution for 2020. Zenodo. "
            "https://doi.org/10.5281/zenodo.20396072"
        )
        source_years["forestManagement"] = 2020

    if glwd_paths:
        source_datasets.append("Global Lakes and Wetlands Database version 2.0")
        source_dois.append("10.6084/m9.figshare.28519994")
        source_licenses.append("CC BY 4.0 (GLWD v2)")
        source_license_urls.append("https://creativecommons.org/licenses/by/4.0/")
        source_attributions.append(
            "Lehner, B., Anand, M., Fluet-Chouinard, E., Tan, F., Aires, F., Allen, G.H., "
            "Bousquet, P., Canadell, J.G., Davidson, N., Ding, M., Finlayson, C.M., "
            "Gumbricht, T., Hilarides, L., Hugelius, G., Jackson, R.B., Korver, M.C., "
            "Liu, L., McIntyre, P.B., Matthews, E., Nagy, S., Olefeldt, J., Pavelsky, T.M., "
            "Pekel, J.-F., Poulter, B., Prigent, C., Wang, J., Worthington, T.A., "
            "Yamazaki, D., Zhang, X., and Thieme, M. (2025). Mapping the world's inland "
            "surface waters: an upgrade to the Global Lakes and Wetlands Database (GLWD v2). "
            "Earth System Science Data, 17, 2277-2329. "
            "https://doi.org/10.5194/essd-17-2277-2025"
        )
        source_years["glwd"] = 2020

    if human_modification_paths:
        source_datasets.append("Global Human Modification v3 2022 all-threats layer at 300 m")
        source_dois.append("10.5281/zenodo.14502573")
        source_licenses.append("CC BY 4.0 (Global Human Modification v3)")
        source_license_urls.append("https://creativecommons.org/licenses/by/4.0/")
        source_attributions.append(
            "Theobald, D.M., Oakleaf, J.R., Moncrieff, G., Voigt, M., Kiesecker, J., "
            "and Kennedy, C.M. (2025). Global extent and change in human modification "
            "of terrestrial ecosystems from 1990 to 2022. Scientific Data, 12, 489. "
            "https://doi.org/10.1038/s41597-025-04892-2"
        )
        source_years["humanModification"] = 2022

    if climate_paths:
        source_datasets.append("Köppen-Geiger climate classification 1991-2020 at 1 km")
        source_dois.append("10.1038/s41597-023-02549-6")
        source_licenses.append("CC BY 4.0 (Köppen-Geiger climate classification)")
        source_license_urls.append("https://creativecommons.org/licenses/by/4.0/")
        source_attributions.append(
            "Beck, H.E., McVicar, T.R., Vergopolan, N., Berg, A., Lutsko, N.J., "
            "Dufour, A., Zeng, Z., Jiang, X., van Dijk, A.I.J.M., and Miralles, D.G. "
            "(2023). High-resolution (1 km) Köppen-Geiger maps for 1901-2099 based on "
            "constrained CMIP6 projections. Scientific Data, 10, 724. "
            "https://doi.org/10.1038/s41597-023-02549-6"
        )
        source_years["climate"] = 2020

    if river_paths:
        source_datasets.append("HydroRIVERS v1.0")
        source_dois.append("10.1002/hyp.9740")
        source_licenses.append("HydroSHEDS License Agreement (HydroRIVERS)")
        source_license_urls.append("https://data.hydrosheds.org/file/technical-documentation/HydroSHEDS_TechDoc_v1_4.pdf")
        source_attributions.append(
            "Lehner, B., Grill G. (2013). Global river hydrography and network routing: "
            "baseline data and new approaches to study the world's large river systems. "
            "Hydrological Processes, 27(15), 2171–2186. doi:10.1002/hyp.9740."
        )
        source_years["rivers"] = 2013

    if not source_datasets:
        raise RuntimeError("no natural source dataset was declared")

    manifest = {
        "schemaVersion": 1,
        "datasetId": args.dataset_id,
        "description": "Natural-only RGBA land-cover tiles aligned to REGNARIS XYZ terrain.",
        "sourceDataset": " + ".join(source_datasets),
        "sourceYear": max(source_years.values()),
        "sourceYears": source_years,
        "sourceDoi": "; ".join(source_dois),
        "sourceLicense": "; ".join(source_licenses),
        "sourceLicenseUrls": source_license_urls,
        "sourceAttribution": "\\n".join(source_attributions),
        "dataQuality": (
            "The 100 m forest-management classification is experimental; "
            "only class 11 (unmanaged naturally regenerating forest) is rendered."
            if forest_management_paths else
            "Natural classes are included only when their required evidence masks are present."
        ),
        "coordinateReferenceSystem": "EPSG:3857",
        "tileScheme": "XYZ",
        "tileFormat": "PNG RGBA",
        "resampling": "nearest",
        "tileResolution": resolution,
        "worldcoverMinimumZoom": getattr(args, "worldcover_min_zoom", 0),
        "availableZooms": sorted({int(record["z"]) for record in records}),
        "policy": {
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
        },
        "sourceManifests": source_manifests,
        "maskSources": {
            "worldcover": [source_display_name(path) for path in worldcover_paths],
            "naturalness": [source_display_name(path) for path in natural_paths],
            "bareGround": [source_display_name(path) for path in bare_ground_paths],
            "forestManagement": [source_display_name(path) for path in forest_management_paths],
            "hydrography": [source_display_name(path) for path in hydro_paths],
            "wetlands": [source_display_name(path) for path in wetland_paths],
            "rivers": [source_display_name(path) for path in river_paths],
            "riverMinimumZoom": args.river_min_zoom,
            "snow": [source_display_name(path) for path in snow_paths],
            "glwd": [source_display_name(path) for path in glwd_paths],
            "climate": [source_display_name(path) for path in climate_paths],
            "humanModification": [
                source_display_name(path) for path in human_modification_paths
            ],
        },
        "tiles": records,
    }
    manifest_path = output / "natural-landcover.json"
    temporary = output / "natural-landcover.json.tmp"
    temporary.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    temporary.replace(manifest_path)
    print(f"Created {len(records)} natural land-cover tiles: {manifest_path}")
    return manifest_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worldcover", action="append", default=[],
                        help="WorldCover class GeoTIFF or directory; repeatable")
    parser.add_argument("--naturalness", action="append", default=[],
                        help="Independent natural vegetation mask GeoTIFF or directory")
    parser.add_argument("--bare-ground-mask", action="append", default=[],
                        help="Independent natural geology/landform mask GeoTIFF or directory")
    parser.add_argument("--forest-management", action="append", default=[],
                        help="Forest management type GeoTIFF; only class 11 is accepted as unmanaged forest")
    parser.add_argument("--river-min-zoom", type=int, default=4,
                        help="Minimum zoom level for vector river rasterization")
    parser.add_argument("--worldcover-min-zoom", type=int, default=4,
                        help="Minimum zoom level for spatially subset remote WorldCover COG reads")
    parser.add_argument("--rivers", action="append", default=[],
                        help="HydroRIVERS vector dataset (Shapefile or GeoPackage); repeatable")
    parser.add_argument("--wetlands", action="append", default=[],
                        help="Independent natural wetland inventory mask GeoTIFF or directory")
    parser.add_argument("--hydrography", action="append", default=[],
                        help="Natural inland water/wetland mask GeoTIFF or directory")
    parser.add_argument("--glwd", action="append", default=[],
                        help="GLWD v2 main-class raster or source manifest")
    parser.add_argument("--climate", action="append", default=[],
                        help="Köppen-Geiger categorical climate raster or COG URL")
    parser.add_argument("--human-modification", action="append", default=[],
                        help="GHM v3 2022 all-threats float32 COG or source manifest")
    parser.add_argument("--snow-mask", action="append", default=[],
                        help="Snow/ice observation or climate mask GeoTIFF or directory")
    parser.add_argument("--output", required=True)
    parser.add_argument("--dataset-id", default="regnaris-natural-landcover-worldcover2021")
    parser.add_argument("--zoom-min", type=int, default=0)
    parser.add_argument("--zoom-max", type=int, default=6)
    parser.add_argument("--resolution", type=int, default=257)
    parser.add_argument("--max-tiles", type=int, default=6000)
    return parser.parse_args()


def main() -> int:
    try:
        manifest = build_tiles(parse_args())
    except Exception as exc:
        print(f"Natural land-cover generation failed: {exc}", file=sys.stderr)
        return 1
    print(f"Natural land-cover generation complete: {manifest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
