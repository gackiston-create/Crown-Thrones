#!/usr/bin/env python3
"""Measure a Unity camera transition with SSIM, optical flow, LPIPS and frame timings."""
from __future__ import annotations
import argparse,csv,json,math,subprocess
from pathlib import Path
import cv2,lpips,numpy as np,torch
from PIL import Image
from skimage.metrics import structural_similarity

def main():
 p=argparse.ArgumentParser()
 p.add_argument("--frames",required=True);p.add_argument("--timing",required=True)
 p.add_argument("--output",required=True);p.add_argument("--metrics",required=True)
 p.add_argument("--keyframes",required=True);p.add_argument("--fps",type=int,default=30);a=p.parse_args()
 files=sorted(Path(a.frames).glob("frame_*.png"))
 if len(files)<2:raise RuntimeError(f"Expected PNG sequence, got {len(files)} frames")
 rgb_frames=[];gray_frames=[];frame_checks=[];size=None
 for f in files:
  with Image.open(f) as im:
   rgb=np.asarray(im.convert("RGB"))
  if size is None:size=rgb.shape[1],rgb.shape[0]
  if (rgb.shape[1],rgb.shape[0])!=size:raise RuntimeError(f"Frame size mismatch: {f}")
  gray=cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY);std=float(gray.std());mean=float(gray.mean())
  corner=rgb[0,0].astype(np.int16);coverage=float(np.any(np.abs(rgb.astype(np.int16)-corner)>3,axis=2).mean())
  clipped=float(np.mean(np.all(rgb>=250,axis=2)))
  h,w=gray.shape
  center=rgb[int(h*0.30):int(h*0.70),int(w*0.30):int(w*0.70)].astype(np.float32)
  # REGNARIS terrain renders are earth-toned; sea is blue/cyan. This catches
  # a camera transition that points into empty ocean while outer pixels remain visible.
  center_land=((center[:,:,0]>40.0)&(center[:,:,0]>center[:,:,2]*1.12)&
               (center[:,:,1]>center[:,:,2]*1.04)).mean()
  if mean<4 and float(np.mean(gray<8))>0.98 or std<1 or coverage<0.005 or clipped>0.995:
   raise RuntimeError(f"Black/blank/burnt frame {f.name}: mean={mean:.2f} std={std:.2f} coverage={coverage:.4f} clipped={clipped:.4f}")
  if center_land<0.01:
   raise RuntimeError(f"Transition lost terrain at image center in {f.name}: center_land_coverage={center_land:.4f}")
  rgb_frames.append(rgb);gray_frames.append(gray)
  frame_checks.append({"frame":f.name,"meanLuma":mean,"lumaStd":std,"coverage":coverage,
   "centerLandCoverage":float(center_land),"clippedFraction":clipped})
 with Path(a.timing).open(newline="",encoding="utf-8") as f:timing=list(csv.DictReader(f))
 if len(timing)!=len(files):raise RuntimeError(f"Timing rows {len(timing)} != frames {len(files)}")
 render_ms=[float(x["render_ms"]) for x in timing]
 if any(not math.isfinite(x) or x<=0 for x in render_ms):raise RuntimeError("Invalid frame render time")
 original_torch_load=torch.load
 def trusted_lpips_load(*args,**kwargs):
  kwargs.setdefault("weights_only",False)
  return original_torch_load(*args,**kwargs)
 torch.load=trusted_lpips_load
 try:model=lpips.LPIPS(net="alex",verbose=False).eval()
 finally:torch.load=original_torch_load
 def tensor(frame):
  x=cv2.resize(frame,(64,64),interpolation=cv2.INTER_AREA)
  return torch.from_numpy(x.transpose(2,0,1)).float().unsqueeze(0)/127.5-1.0
 ssim_values=[];flow_means=[];flow_p95=[];lpips_values=[]
 with torch.no_grad():
  for i in range(1,len(files)):
   ssim_values.append(float(structural_similarity(rgb_frames[i-1],rgb_frames[i],channel_axis=2,data_range=255)))
   flow=cv2.calcOpticalFlowFarneback(gray_frames[i-1],gray_frames[i],None,0.5,3,21,3,5,1.2,0)
   mag=np.linalg.norm(flow,axis=2);flow_means.append(float(mag.mean()));flow_p95.append(float(np.percentile(mag,95)))
   lpips_values.append(float(model(tensor(rgb_frames[i-1]),tensor(rgb_frames[i])).item()))
 keydir=Path(a.keyframes);keydir.mkdir(parents=True,exist_ok=True)
 for pct,idx in zip((0,25,50,75,100),(0,round((len(files)-1)*.25),round((len(files)-1)*.5),round((len(files)-1)*.75),len(files)-1)):
  Image.fromarray(rgb_frames[idx]).save(keydir/f"transition_{pct:03d}.png")
 output=Path(a.output);output.parent.mkdir(parents=True,exist_ok=True)
 subprocess.run(["ffmpeg","-y","-hide_banner","-loglevel","error","-framerate",str(a.fps),
  "-i",str(Path(a.frames)/"frame_%05d.png"),"-frames:v",str(len(files)),"-c:v","libx264",
  "-preset","medium","-crf","16","-pix_fmt","yuv420p","-movflags","+faststart",str(output)],check=True)
 probe=subprocess.run(["ffprobe","-v","error","-show_entries","stream=codec_name,width,height,avg_frame_rate,nb_frames",
  "-show_entries","format=duration,size","-of","json",str(output)],check=True,text=True,capture_output=True)
 info=json.loads(probe.stdout);stream=info["streams"][0]
 if stream["codec_name"]!="h264" or int(stream["nb_frames"])!=len(files):raise RuntimeError(f"MP4 verification failed: {info}")

 # Decode representative frames from the encoded H.264 MP4 and compare each to
 # the source PNG sequence so both FFmpeg encode and decode paths are exercised.
 extraction_dir=output.parent/"ffmpeg-extracted"
 extraction_dir.mkdir(parents=True,exist_ok=True)
 for previous in extraction_dir.glob("decoded_*.png"): previous.unlink()
 sample_indices=sorted(set((0,round((len(files)-1)*.25),round((len(files)-1)*.5),
                            round((len(files)-1)*.75),len(files)-1)))
 select_expression="+".join(f"eq(n,{idx})" for idx in sample_indices)
 subprocess.run(["ffmpeg","-y","-hide_banner","-loglevel","error","-i",str(output),
  "-vf",f"select='{select_expression}'","-vsync","0","-frames:v",str(len(sample_indices)),
  str(extraction_dir/"decoded_%03d.png")],check=True)
 decoded_files=sorted(extraction_dir.glob("decoded_*.png"))
 if len(decoded_files)!=len(sample_indices):
  raise RuntimeError(f"FFmpeg extraction returned {len(decoded_files)} frames, expected {len(sample_indices)}")
 decoded_ssim=[];decoded_dimensions=[]
 for source_index,decoded_path in zip(sample_indices,decoded_files):
  with Image.open(decoded_path) as im:
   decoded=np.asarray(im.convert("RGB"))
   decoded_dimensions.append([im.width,im.height])
  if decoded.shape!=rgb_frames[source_index].shape:
   raise RuntimeError(f"FFmpeg decoded dimensions changed: {decoded_path}")
  decoded_ssim.append(float(structural_similarity(
   rgb_frames[source_index],decoded,channel_axis=2,data_range=255)))
 if min(decoded_ssim)<0.90:
  raise RuntimeError(f"FFmpeg round-trip SSIM too low: {min(decoded_ssim):.4f}")
 image_magick=subprocess.run(["identify","-format","%wx%h",*[str(p) for p in decoded_files]],
  check=True,text=True,capture_output=True).stdout
 expected_magick="".join(f"{size[0]}x{size[1]}" for _ in decoded_files)
 if image_magick!=expected_magick:
  raise RuntimeError(f"ImageMagick decoded-frame dimensions mismatch: {image_magick}")

 acceleration=[abs(flow_means[i]-flow_means[i-1]) for i in range(1,len(flow_means))]
 report={"frameCount":len(files),"resolution":list(size),"video":str(output),"videoInfo":info,
  "ssimAdjacent":{"mean":float(np.mean(ssim_values)),"minimum":float(np.min(ssim_values)),"maximum":float(np.max(ssim_values))},
  "opticalFlow":{"meanPixelsPerFrame":float(np.mean(flow_means)),"meanP95":float(np.mean(flow_p95)),
   "maxMean":float(np.max(flow_means)),"maxAcceleration":float(max(acceleration,default=0))},
  "lpipsAdjacent":{"mean":float(np.mean(lpips_values)),"maximum":float(np.max(lpips_values))},
   "ffmpegRoundTripSSIM":{"minimum":float(np.min(decoded_ssim)),"mean":float(np.mean(decoded_ssim))},
  "renderPerformance":{"meanFrameMs":float(np.mean(render_ms)),"p95FrameMs":float(np.percentile(render_ms,95)),
   "meanRenderFps":float(np.mean([1000/x for x in render_ms])),"minimumRenderFps":float(np.min([1000/x for x in render_ms])),"videoFps":a.fps},
  "frameChecks":{"minimumCoverage":float(min(x["coverage"] for x in frame_checks)),
   "minimumLumaStd":float(min(x["lumaStd"] for x in frame_checks)),
   "minimumCenterLandCoverage":float(min(x["centerLandCoverage"] for x in frame_checks)),
   "maximumClippedFraction":float(max(x["clippedFraction"] for x in frame_checks)),"invalidFrames":0},
  "ffmpegRoundTrip":{"extractedFrames":len(decoded_files),"sourceFrameIndices":sample_indices,
   "decodedFrameDimensions":decoded_dimensions,"ssimAgainstSource":{"minimum":float(min(decoded_ssim)),
   "mean":float(np.mean(decoded_ssim))},"imageMagickIdentify":image_magick},
  "keyframes":[str(keydir/f"transition_{p:03d}.png") for p in (0,25,50,75,100)]}
 metrics=Path(a.metrics);metrics.parent.mkdir(parents=True,exist_ok=True);metrics.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
 with metrics.with_suffix(".csv").open("w",newline="",encoding="utf-8") as f:
  w=csv.writer(f);w.writerow(["pair","ssim","optical_flow_mean","optical_flow_p95","lpips"])
  for i in range(len(ssim_values)):w.writerow([i,ssim_values[i],flow_means[i],flow_p95[i],lpips_values[i]])
 print("REGNARIS_TRANSITION_VIDEO_VALIDATION=PASS");print(json.dumps(report,indent=2))
if __name__=="__main__":main()
