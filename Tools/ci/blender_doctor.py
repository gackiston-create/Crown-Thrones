#!/usr/bin/env python3
"""Small deterministic Blender geometry/export smoke test for CI and doctor.sh."""
import bpy
from pathlib import Path
import os

out = Path(os.environ.get("REGNARIS_DOCTOR_OUTPUT", "BuildData/Doctor"))
out.mkdir(parents=True, exist_ok=True)
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
bpy.ops.mesh.primitive_grid_add(x_subdivisions=17, y_subdivisions=17, size=2.0)
obj = bpy.context.object
obj.name = "REGNARIS_Doctor_Terrain_Grid"
for v in obj.data.vertices:
    v.co.z = 0.08 * (v.co.x * v.co.x + v.co.y * v.co.y)
obj.data.update()
blend = out / "regnaris_doctor.blend"
glb = out / "regnaris_doctor.glb"
bpy.ops.wm.save_as_mainfile(filepath=str(blend))
bpy.ops.export_scene.gltf(filepath=str(glb), export_format="GLB")
assert blend.is_file() and blend.stat().st_size > 0
assert glb.is_file() and glb.stat().st_size > 0
print("REGNARIS_BLENDER_DOCTOR=PASS", bpy.app.version_string, len(obj.data.vertices), len(obj.data.polygons))
