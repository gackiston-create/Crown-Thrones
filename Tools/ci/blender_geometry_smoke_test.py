import bpy
import math
import os

out_dir = os.environ.get("REGNARIS_BLENDER_TEST_OUTPUT", "BuildData/BlenderSmokeTest")
os.makedirs(out_dir, exist_ok=True)
blend_path = os.path.join(out_dir, "regnaris_procedural_terrain_smoke_test.blend")

# Start from a clean scene and generate an actual subdivided terrain mesh.
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)

segments = 32
verts = []
faces = []
for y in range(segments + 1):
    for x in range(segments + 1):
        verts.append((x / segments - 0.5, y / segments - 0.5, 0.0))
for y in range(segments):
    for x in range(segments):
        a = y * (segments + 1) + x
        b = a + 1
        c = b + segments + 1
        d = a + segments + 1
        faces.append((a, b, c, d))

mesh = bpy.data.meshes.new("REGNARIS_ProceduralTerrain_Mesh")
mesh.from_pydata(verts, [], faces)
mesh.update()
terrain = bpy.data.objects.new("REGNARIS_ProceduralTerrain", mesh)
bpy.context.collection.objects.link(terrain)
bpy.context.view_layer.objects.active = terrain
terrain.select_set(True)

subd = terrain.modifiers.new("TerrainResolution", "SUBSURF")
subd.subdivision_type = "CATMULL_CLARK"
subd.levels = 2
subd.render_levels = 2
bpy.ops.object.modifier_apply(modifier=subd.name)

texture = bpy.data.textures.new("REGNARIS_ElevationNoise", type="CLOUDS")
texture.noise_scale = 0.12
displace = terrain.modifiers.new("NaturalElevation", "DISPLACE")
displace.texture = texture
displace.strength = 0.22
displace.mid_level = 0.5
bpy.ops.object.modifier_apply(modifier=displace.name)

# Add a non-destructive smooth shading pass and persist a native Blender scene.
for polygon in terrain.data.polygons:
    polygon.use_smooth = True
bpy.ops.wm.save_as_mainfile(filepath=blend_path)

# Export an interchange asset suitable for Unity and validate it by importing
# it into a clean Blender scene. This tests the real Blender-to-game pipeline.
glb_path = os.path.join(out_dir, "regnaris_procedural_terrain_smoke_test.glb")
bpy.ops.export_scene.gltf(filepath=glb_path, export_format="GLB", export_apply=True)
assert os.path.isfile(glb_path) and os.path.getsize(glb_path) > 1024, "GLB export is missing or unexpectedly small"

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=glb_path)
terrain = bpy.data.objects.get("REGNARIS_ProceduralTerrain")
assert terrain is not None, "GLB terrain object was not restored"
assert terrain.type == "MESH", "Imported GLB terrain is not a mesh"
vertex_count = len(terrain.data.vertices)
z_values = [v.co.z for v in terrain.data.vertices]
z_range = max(z_values) - min(z_values)
assert vertex_count >= 10000, f"Insufficient terrain resolution: {vertex_count}"
assert z_range > 0.01, f"Procedural displacement produced a flat mesh: {z_range}"
assert all(math.isfinite(v) for v in z_values), "Non-finite terrain elevations detected"

# Finally, reopen the native .blend file too, proving both deliverables survive.
bpy.ops.wm.open_mainfile(filepath=blend_path)
saved_terrain = bpy.data.objects.get("REGNARIS_ProceduralTerrain")
assert saved_terrain is not None and saved_terrain.type == "MESH", "Native Blender scene failed to reopen"

print("REGNARIS_BLENDER_GEOMETRY_TEST=PASS")
print(f"REGNARIS_BLENDER_VERSION={bpy.app.version_string}")
print(f"REGNARIS_TERRAIN_VERTICES={vertex_count}")
print(f"REGNARIS_TERRAIN_ELEVATION_RANGE={z_range:.6f}")
print(f"REGNARIS_TERRAIN_BLEND={blend_path}")
print(f"REGNARIS_TERRAIN_GLB={glb_path}")
