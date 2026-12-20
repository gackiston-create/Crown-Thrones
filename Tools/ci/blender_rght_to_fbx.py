#!/usr/bin/env python3
"""Convert real REGNARIS RGHT elevation tiles into Blender scenes and Unity FBX meshes.

The converter validates the RGHT header, raw-DEFLATE payload, CRC32 and manifest
SHA-256 before building geometry. It exports the three regional zoom-6 center
tiles used by RegionalPreviewRender. The production preview uses stride one to
retain the full 1025x1025 elevation grid and its original geographic footprint.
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
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from terrain_relief import enhance_height_samples

HEADER = struct.Struct("<4sHHIIfffI")
REGIONS = (
    ("Alps_Central_Europe", 46.5, 9.0),
    ("Greece_Aegean_Anatolia", 38.2, 23.0),
    ("Caucasus", 42.2, 44.0),
)
PREVIEW_ZOOM = 6
BUILT_OBJECTS = {}


def find_map(root, provider, stem):
    if not root:
        return None
    folder = os.path.join(root, provider)
    for extension in (".jpg", ".png", ".jpeg", ".tif", ".tiff"):
        candidate = os.path.join(folder, stem + extension)
        if os.path.isfile(candidate):
            return candidate
    return None


def create_pbr_material(name, root, provider, prefix, fallback):
    material = bpy.data.materials.new(name)
    material.diffuse_color = (*fallback, 1.0)
    material.use_nodes = True
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    shader = nodes.get("Principled BSDF")
    if shader is None:
        return material

    albedo_path = find_map(root, provider, prefix + "_albedo")
    roughness_path = find_map(root, provider, prefix + "_roughness")
    normal_path = find_map(root, provider, prefix + "_normal")

    def image_node(path, label, non_color=False):
        if not path:
            return None
        image = bpy.data.images.load(path, check_existing=True)
        if non_color:
            image.colorspace_settings.name = "Non-Color"
        node = nodes.new("ShaderNodeTexImage")
        node.label = label
        node.image = image
        node.interpolation = "Linear"
        node.extension = "REPEAT"
        return node

    albedo = image_node(albedo_path, name + " albedo")
    roughness = image_node(roughness_path, name + " roughness", True)
    normal = image_node(normal_path, name + " normal", True)
    if albedo:
        links.new(albedo.outputs["Color"], shader.inputs["Base Color"])
    if roughness:
        links.new(roughness.outputs["Color"], shader.inputs["Roughness"])
    if normal:
        normal_node = nodes.new("ShaderNodeNormalMap")
        normal_node.inputs["Strength"].default_value = 0.45
        links.new(normal.outputs["Color"], normal_node.inputs["Color"])
        links.new(normal_node.outputs["Normal"], shader.inputs["Normal"])
    return material


def apply_cc0_materials(obj, materials_root):
    ground = create_pbr_material(
        "REGNARIS CC0 Ground", materials_root, "ambientCG", "ground", (0.31, 0.28, 0.22))
    rock = create_pbr_material(
        "REGNARIS CC0 Rock", materials_root, "PolyHaven", "rock", (0.35, 0.32, 0.28))
    obj.data.materials.clear()
    obj.data.materials.append(ground)
    obj.data.materials.append(rock)
    for polygon in obj.data.polygons:
        polygon.material_index = 1 if polygon.normal.z < 0.72 else 0


def render_real_terrain(obj, output_root, samples):
    from mathutils import Vector

    os.makedirs(output_root, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = max(8, int(samples))
    scene.cycles.use_denoising = False  # External pyoidn is the production denoiser.
    scene.render.resolution_x = 960
    scene.render.resolution_y = 540
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.film_transparent = False
    scene.world.color = (0.025, 0.035, 0.05)

    corners = [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
    min_x = min(p.x for p in corners); max_x = max(p.x for p in corners)
    min_y = min(p.y for p in corners); max_y = max(p.y for p in corners)
    min_z = min(p.z for p in corners); max_z = max(p.z for p in corners)
    span = max(max_x - min_x, max_y - min_y)
    target = Vector(((min_x + max_x) * 0.5, (min_y + max_y) * 0.5,
                     (min_z + max_z) * 0.35))
    camera_data = bpy.data.cameras.new("REGNARIS Production Preview Camera")
    camera = bpy.data.objects.new("REGNARIS Production Preview Camera", camera_data)
    scene.collection.objects.link(camera)
    camera.location = target + Vector((span * 0.24, -span * 0.42, span * 0.24))
    camera.rotation_euler = (target - camera.location).to_track_quat("-Z", "Y").to_euler()
    camera_data.lens = 32
    camera_data.clip_end = span * 5.0
    scene.camera = camera

    sun_data = bpy.data.lights.new("REGNARIS Production Sun", type="SUN")
    sun = bpy.data.objects.new("REGNARIS Production Sun", sun_data)
    scene.collection.objects.link(sun)
    sun.location = target + Vector((-span * 0.5, -span * 0.4, span))
    sun.rotation_euler = (target - sun.location).to_track_quat("-Z", "Y").to_euler()
    sun_data.energy = 2.0
    sun_data.angle = math.radians(0.8)

    region = obj.name.replace("REGNARIS_BlenderTerrain_", "")
    destination = os.path.join(output_root, "blender-rght-" + region + ".png")
    scene.render.filepath = destination
    bpy.context.view_layer.objects.active = obj

    # The three exported regional tiles intentionally share the same local
    # origin because Unity positions each tile from its own geographic key.
    # Isolate the requested object so coincident local meshes cannot stack in
    # Blender's independent material-reference renders.
    render_visibility = {item: item.hide_render for item in BUILT_OBJECTS.values()}
    try:
        for item in BUILT_OBJECTS.values():
            item.hide_render = item is not obj
        bpy.ops.render.render(write_still=True)
        if not os.path.isfile(destination) or os.path.getsize(destination) < 4096:
            raise RuntimeError("Real NOAA Blender preview missing or too small: " + destination)
    finally:
        for item, was_hidden in render_visibility.items():
            item.hide_render = was_hidden
        bpy.data.objects.remove(camera, do_unlink=True)
        bpy.data.objects.remove(sun, do_unlink=True)
        scene.camera = None
    print("REGNARIS_BLENDER_REAL_TERRAIN_RENDER=PASS " + destination)
    return destination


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
    # Match Unity's single row-wise Mercator correction, then apply the same
    # conservative peak/ruggedness filter used by TerrainTileMeshFactory.
    corrected_samples = list(samples)
    for row in range(height):
        northing = tile_north - (row / (height - 1)) * tile_span
        mercator_radians = max(-math.pi, min(math.pi, northing / earth_radius))
        mercator_scale = math.cosh(mercator_radians)
        row_offset = row * width
        for col in range(width):
            index = row_offset + col
            value = samples[index]
            if math.isfinite(value):
                corrected_samples[index] = value * mercator_scale
    enhanced_samples = enhance_height_samples(corrected_samples, width, height)

    vertices = []
    valid = []
    for row in sampled:
        northing_fraction = 1.0 - (row / (height - 1))
        for col in sampled:
            value = enhanced_samples[row * width + col]
            valid.append(math.isfinite(value))
            elevation = value * vertical_exaggeration if math.isfinite(value) else 0.0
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
    uv_layer = mesh.uv_layers.new(name="REGNARIS_TerrainUV")
    for polygon in mesh.polygons:
        for loop_index in polygon.loop_indices:
            vertex_index = mesh.loops[loop_index].vertex_index
            vx, vy, _ = vertices[vertex_index]
            uv_layer.data[loop_index].uv = (vx / tile_span, vy / tile_span)
        polygon.use_smooth = True
    obj = bpy.data.objects.new("REGNARIS_BlenderTerrain_" + name, mesh)
    bpy.context.collection.objects.link(obj)
    apply_cc0_materials(obj, MATERIALS_ROOT)
    BUILT_OBJECTS[name] = obj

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
    parser.add_argument("--sample-stride", type=int, default=1)
    parser.add_argument("--vertical-exaggeration", type=float, default=4.0)
    parser.add_argument("--materials-root", default="")
    parser.add_argument("--preview-output", default="")
    parser.add_argument("--preview-samples", type=int, default=16)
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
    global MATERIALS_ROOT
    MATERIALS_ROOT = os.path.abspath(args.materials_root) if args.materials_root else ""
    results = []
    for name, latitude, longitude in REGIONS:
        x, y = xyz_tile(latitude, longitude, PREVIEW_ZOOM)
        record = records.get((PREVIEW_ZOOM, x, y))
        if record is None:
            raise FileNotFoundError(f"Manifest lacks center tile for {name}: z{PREVIEW_ZOOM}/{x}/{y}")
        results.append(build_tile(name, record, data_root, output_root, args.sample_stride, args.vertical_exaggeration))

    preview_renders = []
    if args.preview_output:
        for name, _, _ in REGIONS:
            preview_renders.append(render_real_terrain(
                BUILT_OBJECTS[name], os.path.abspath(args.preview_output), args.preview_samples))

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
        "mercatorCorrectionCount": 1,
        "mountainReliefEnhancement": {
            "enabled": True,
            "method": "3x3 prominence and local-ruggedness high-pass; 120 m displacement cap; two-sample tile-edge fade",
            "hillPreservation": "low-relief, low-slope rounded forms are not sharpened",
            "syntheticPeaks": False
        },
        "regions": results,
        "previewRenders": preview_renders,
        "previewSamples": args.preview_samples if args.preview_output else None,
        "cc0MaterialsRoot": MATERIALS_ROOT,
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
