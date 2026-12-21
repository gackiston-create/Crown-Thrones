#!/usr/bin/env python3
"""Validate actual Blender GLB terrain using Trimesh and MeshLab's pymeshlab."""
from __future__ import annotations
import argparse,json,subprocess
from pathlib import Path
import numpy as np,trimesh,pymeshlab

def main():
 p=argparse.ArgumentParser();p.add_argument("assets",nargs="+");p.add_argument("--report",required=True);a=p.parse_args()
 report=[]
 for value in a.assets:
  path=Path(value); mesh=trimesh.load(path,force="mesh",process=True)
  if mesh.is_empty or len(mesh.vertices)<10000 or len(mesh.faces)<10000: raise RuntimeError(f"Under-resolved mesh: {path}")
  if not np.isfinite(np.asarray(mesh.vertices)).all(): raise RuntimeError(f"Non-finite mesh: {path}")
  extents=mesh.extents
  if not np.all(np.isfinite(extents)) or np.any(extents<=0): raise RuntimeError(f"Invalid bounds: {path}")
  ply=path.with_suffix(".validation.ply");mesh.export(ply)
  ms=pymeshlab.MeshSet();ms.load_new_mesh(str(ply));mlv=ms.current_mesh().vertex_number();mlf=ms.current_mesh().face_number()
  if mlv<10000 or mlf<10000: raise RuntimeError(f"MeshLab readback failed: {path}")
  subprocess.run(["node",str(Path(__file__).with_name("validate_gltf.js")),str(path)],check=True)
  subprocess.run(["gltf-transform","inspect",str(path)],check=True,stdout=subprocess.DEVNULL)
  report.append({"asset":str(path),"trimeshVertices":len(mesh.vertices),"trimeshFaces":len(mesh.faces),
   "meshLabVertices":mlv,"meshLabFaces":mlf,"bounds":extents.tolist(),
   "gltfValidator":"PASS","gltfTransform":"PASS"})
  ply.unlink(missing_ok=True)
 Path(a.report).parent.mkdir(parents=True,exist_ok=True)
 Path(a.report).write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
 print("REGNARIS_BLENDER_MESH_VALIDATION=PASS");print(json.dumps(report,indent=2))
if __name__=="__main__":main()
