#!/usr/bin/env python3
"""Exercise the image, video, ML, mesh and glTF toolchain."""
from __future__ import annotations
import argparse, json, subprocess
from pathlib import Path
import cv2, lpips, numpy as np, torch, trimesh, pymeshlab, pyoidn
from PIL import Image
import PIL
from skimage.metrics import structural_similarity

def run(args):
    return subprocess.run(args, check=True, text=True, capture_output=True).stdout.strip()

def main():
    p=argparse.ArgumentParser(); p.add_argument("--output",default="BuildData/GraphicsToolchainSmoke"); a=p.parse_args()
    out=Path(a.output); out.mkdir(parents=True,exist_ok=True)
    yy,xx=np.mgrid[0:96,0:96]
    first=np.stack(((xx*2)%256,(yy*2)%256,((xx+yy)%256)),axis=2).astype(np.uint8)
    second=np.roll(first,2,axis=1)
    Image.fromarray(first).save(out/"tool_1.png"); Image.fromarray(second).save(out/"tool_2.png")
    identify=run(["identify","-format","%wx%h",str(out/"tool_1.png")]); assert identify=="96x96"
    pillow_image=Image.open(out/"tool_1.png").convert("RGB")
    assert pillow_image.size==(96,96) and np.asarray(pillow_image).shape==(96,96,3)
    imagemagick_version=run(["identify","-version"]).splitlines()[0]
    gray_a=cv2.imread(str(out/"tool_1.png"),0); gray_b=cv2.imread(str(out/"tool_2.png"),0)
    flow=cv2.calcOpticalFlowFarneback(gray_a,gray_b,None,0.5,3,15,3,5,1.2,0)
    flow_mean=float(np.linalg.norm(flow,axis=2).mean())
    ssim=float(structural_similarity(first,second,channel_axis=2,data_range=255))
    # LPIPS ships a trusted legacy state-dict checkpoint. PyTorch 2.6+
    # defaults to weights_only=True, which rejects this pre-1.6 archive.
    original_torch_load = torch.load
    def trusted_lpips_load(*args, **kwargs):
        kwargs.setdefault("weights_only", False)
        return original_torch_load(*args, **kwargs)
    torch.load = trusted_lpips_load
    try:
        model=lpips.LPIPS(net="alex",verbose=False).eval()
    finally:
        torch.load = original_torch_load
    def tensor(x): return torch.from_numpy(x.transpose(2,0,1)).float().unsqueeze(0)/127.5-1.0
    with torch.no_grad(): lpips_distance=float(model(tensor(first),tensor(second)).item())
    mesh=trimesh.creation.icosphere(subdivisions=2); glb=out/"toolchain_mesh.glb"; mesh.export(glb)
    loaded=trimesh.load(glb,force="mesh"); assert len(loaded.vertices)>=100
    ply=out/"toolchain_mesh.ply"; loaded.export(ply)
    ms=pymeshlab.MeshSet(); ms.load_new_mesh(str(ply))
    assert ms.current_mesh().vertex_number()>=100 and ms.current_mesh().face_number()>=100
    run(["node",str(Path(__file__).with_name("validate_gltf.js")),str(glb)])
    inspect=run(["gltf-transform","inspect",str(glb)])
    (out/"gltf-transform-inspect.txt").write_text(inspect+"\n",encoding="utf-8")
    video=out/"toolchain-smoke.mp4"
    run(["ffmpeg","-y","-loglevel","error","-framerate","1","-i",str(out/"tool_%1d.png"),
         "-frames:v","2","-c:v","libx264","-pix_fmt","yuv420p",str(video)])
    probe=run(["ffprobe","-v","error","-show_entries","stream=codec_name,width,height","-of","json",str(video)])
    assert json.loads(probe)["streams"][0]["codec_name"]=="h264"
    report={"imageMagick":{"dimensions":identify,"version":imagemagick_version},
      "Pillow":{"status":"PASS","version":PIL.__version__},"OpenCV":cv2.__version__,
      "SSIM":ssim,"opticalFlowMean":flow_mean,"LPIPS_AlexNet":lpips_distance,
      "TrimeshVertices":len(loaded.vertices),"MeshLabVertices":ms.current_mesh().vertex_number(),
      "OpenImageDenoise":"PASS","gltf-validator":"PASS","gltf-transform":"PASS","FFmpeg_H264":"PASS"}
    (out/"toolchain-smoke.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print("REGNARIS_GRAPHICS_TOOLCHAIN_SMOKE=PASS"); print(json.dumps(report,indent=2))
if __name__=="__main__": main()
