#!/usr/bin/env python3
"""Convert real REGNARIS RGHT elevation tiles into Blender scenes and Unity FBX meshes.

The converter validates the RGHT header, raw-DEFLATE payload, CRC32 and manifest
SHA-256 before building geometry. It exports the three regional zoom-6 center
tiles used by RegionalPreviewRender. A stride of two keeps the FBX at 513x513
while retaining the original geographic footprint and metre elevations.
"""
import argparse
import hashlib
import json
import math
import os
import sys
import struct
import zlib

import bpy

HEADER = struct.Struct("<4sHHIIfffI")
REGIONS = (
    ("Alps_Central_Europe", 46.5, 9.0),
    ("Greece_Aegean_Anatolia", 38.2, 23.0),
    ("Caucasus", 42.2, 44.0),
)
PREVIEW_ZOOM = 6


def xyz_tile(latitude, longitude, zoom):
    count = 1 << zoom
    lat = max(-85.0511287798066, min(85.0511287798066, latitude))
    x = int(math.floor((longitude + 180.0) / 360.0 * count))
    lat_rad = math.radians(lat)
    y = int(math.floor((1.0 - math.asinh(math.tan(lat_rad)) / math.pi) * 0.5 * count))
    return max(0, min(count - 1, x)), max(0, min(count - 1, y))


def read_rght(path, expected_sha):
    raw = open(path, "rb").read()
    actual_sha = hashlib.sha256(raw).hexdigest()
    if expected_sha and actual_sha.lower() != expected_sha.lower():
        raise ValueError(f"SHA-256 mismatch for {path}")
    if len(raw) < HEADER.size:
        raise ValueError(f"Truncated RGHT file: {path}")
    magic, version, flags, width, height, minimum, maximum, nodata, crc = HEADER.unpack_from(raw)
    if magic != b"RGHT" or version != 1 or flags & ~1:
        raise ValueError(f"Unsupported RGHT header: {path}")
    if width < 2 or height < 2 or width > 1025 or height > 1025:
        raise ValueError(f"Invalid RGHT dimensions {width}x{height}: {path}")
    compressed = raw[HEADER.size:]
    if flags & 1:
        payload = zlib.decompress(compressed, -15)
    else:
        payload = compressed
    if len(payload) != width * height * 4:
        raise ValueError(f"RGHT payload length mismatch: {path}")
    if (zlib.crc32(payload) & 0xFFFFFFFF) != crc:
        raise ValueError(f"RGHT CRC32 mismatch: {path}")
    samples = struct.unpack("<" + "f" * (width * height), payload)
    finite = [v for v in samples if math.isfinite(v)]
    if not finite:
        raise ValueError(f"RGHT tile has no finite elevation samples: {path}")
    if abs(min(finite) - minimum) > 0.06 or abs(max(finite) - maximum) > 0.06:
        raise ValueError(f"RGHT elevation metadata mismatch: {path}")
    return width, height, samples, min(finite), max(finite), actual_sha


def build_tile(name, record, data_root, output_root, stride, vertical_exaggeration):
    source = os.path.abspath(os.path.join(data_root, record["path"]))
    width, height, samples, minimum, maximum, digest = read_rght(source, record.get("checksum"))
    if width != height:
        raise ValueError(f"Unity terrain tiles must be square: {source}")
    if (width - 1) % stride:
        raise ValueError(f"Sample stride {stride} does not preserve the tile boundary for {width}px")
    sampled = list(range(0, width, stride))
    if sampled[-1] != width - 1:
        sampled.append(width - 1)
    out_res = len(sampled)
    earth_radius = 6378137.0
    world_half_width = math.pi * earth_radius
    tile_span = (2.0 * world_half_width) / (1 << int(record["z"]))
    tile_north = world_half_width - int(record["y"]) * tile_span
    vertices = []
    valid = []
    for row in sampled:
        northing_fraction = 1.0 - (row / (height - 1))
        northing = tile_north - (row / (height - 1)) * tile_span
        mercator_radians = max(-math.pi, min(math.pi, northing / earth_radius))
        mercator_scale = math.cosh(mercator_radians)
        for col in sampled:
            value = samples[row * width + col]
            valid.append(math.isfinite(value))
            elevation = value * vertical_exaggeration * mercator_scale if math.isfinite(value) else 0.0
            vertices.append((tile_span * col / (width - 1),
                             tile_span * northing_fraction,
                             elevation))
    faces = []
    for row in range(out_res - 1):
        for col in range(out_res - 1):
            a = row * out_res + col
            b = a + 1
            d = a + out_res
            c = d + 1
            if valid[a] and valid[b] and valid[c] and valid[d]:
                # XY is east/north, Z is elevation; this winding faces upward.
                faces.append((a, d, c, b))
    if not faces:
        raise ValueError(f"No valid terrain faces generated for {name}")

    mesh = bpy.data.meshes.new("REGNARIS_RGHT_" + name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new("REGNARIS_BlenderTerrain_" + name, mesh)
    bpy.context.collection.objects.link(obj)
    for polygon in mesh.polygons:
        polygon.use_smooth = True

    # FBX converts Blender Z-up coordinates into Unity Y-up coordinates.
    for existing in bpy.context.selected_objects:
        existing.select_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    fbx_path = os.path.join(output_root, "REGNARIS_Blender_" + name + ".fbx")
    glb_path = os.path.join(output_root, "REGNARIS_Blender_" + name + ".glb")
    bpy.ops.export_scene.gltf(
        filepath=glb_path,
        export_format="GLB",
        use_selection=True,
        export_apply=True,
    )
    bpy.ops.export_scene.fbx(
        filepath=fbx_path,
        use_selection=True,
        object_types={"MESH"},
        axis_forward="-Z",
        axis_up="Y",
        apply_unit_scale=True,
        # Unity's FBX importer converts the exported centimetre units to metres.
        # Compensate here so one REGNARIS projected metre stays one Unity unit.
        global_scale=1.0,
        use_mesh_modifiers=True,
        mesh_smooth_type="FACE",
        use_custom_props=False,
    )
    print(
        f"REGNARIS_BLENDER_TILE={name} z={record['z']} x={record['x']} y={record['y']} "
        f"source={width}x{height} mesh={out_res}x{out_res} "
        f"vertices={len(vertices)} faces={len(faces)} "
        f"elevation={minimum:.3f}:{maximum:.3f} exaggeration={vertical_exaggeration}x sha256={digest} fbx={fbx_path}"
    )
    return {
        "region": name, "z": record["z"], "x": record["x"], "y": record["y"],
        "sourceResolution": width, "blenderResolution": out_res,
        "vertices": len(vertices), "faces": len(faces),
        "minimumElevationMetres": minimum, "maximumElevationMetres": maximum, "verticalExaggeration": vertical_exaggeration,
        "sourceSha256": digest, "fbx": os.path.basename(fbx_path),
        "glb": os.path.basename(glb_path),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--sample-stride", type=int, default=2)
    parser.add_argument("--vertical-exaggeration", type=float, default=3.0)
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:
        argv = argv[1:]
    args = parser.parse_args(argv)
    if args.sample_stride < 1:
        raise ValueError("sample stride must be >= 1")
    if not math.isfinite(args.vertical_exaggeration) or args.vertical_exaggeration <= 0:
        raise ValueError("vertical exaggeration must be a positive finite number")
    manifest_path = os.path.abspath(args.manifest)
    data_root = os.path.dirname(manifest_path)
    output_root = os.path.abspath(args.output)
    os.makedirs(output_root, exist_ok=True)
    with open(manifest_path, "r", encoding="utf-8") as stream:
        manifest = json.load(stream)
    if manifest.get("tileFormat") != "RGHT" or PREVIEW_ZOOM not in manifest.get("availableZooms", []):
        raise ValueError("Manifest is not a compatible REGNARIS RGHT zoom-6 dataset")
    records = {(int(t["z"]), int(t["x"]), int(t["y"])): t for t in manifest["tiles"]}

    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    results = []
    for name, latitude, longitude in REGIONS:
        x, y = xyz_tile(latitude, longitude, PREVIEW_ZOOM)
        record = records.get((PREVIEW_ZOOM, x, y))
        if record is None:
            raise FileNotFoundError(f"Manifest lacks center tile for {name}: z{PREVIEW_ZOOM}/{x}/{y}")
        results.append(build_tile(name, record, data_root, output_root, args.sample_stride, args.vertical_exaggeration))

    blend_path = os.path.join(output_root, "REGNARIS_Real_RGHT_Terrain.blend")
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    report = {
        "schemaVersion": 1,
        "sourceFormat": "RGHT",
        "sourceDataset": manifest.get("datasetId", ""),
        "sourceAttribution": manifest.get("sourceAttribution", ""),
        "verticalDatum": manifest.get("verticalDatum", ""),
        "elevationUnit": manifest.get("elevationUnit", ""),
        "blenderVersion": bpy.app.version_string,
        "verticalExaggeration": args.vertical_exaggeration,
        "mercatorVerticalCorrection": True,
        "regions": results,
        "blend": os.path.basename(blend_path),
    }
    report_path = os.path.join(output_root, "blender-terrain-report.json")
    with open(report_path, "w", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    for item in results:
        fbx = os.path.join(output_root, item["fbx"])
        if not os.path.isfile(fbx) or os.path.getsize(fbx) < 1024:
            raise RuntimeError(f"Missing or empty Unity FBX export: {fbx}")
        glb = os.path.join(output_root, item["glb"])
        if not os.path.isfile(glb) or os.path.getsize(glb) < 1024:
            raise RuntimeError(f"Missing or empty glTF export: {glb}")
    print("REGNARIS_BLENDER_REAL_RGHT_TO_UNITY_FBX=PASS")
    print(f"REGNARIS_BLENDER_BLEND={blend_path}")
    print(f"REGNARIS_BLENDER_REPORT={report_path}")


if __name__ == "__main__":
    main()
