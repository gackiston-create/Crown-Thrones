#!/usr/bin/env python3
"""Download reproducible 1K CC0 PBR maps from Poly Haven and ambientCG."""
import argparse,hashlib,io,json,shutil,time,urllib.parse,urllib.request,zipfile
from pathlib import Path
UA="REGNARIS/1.0 (https://github.com/gackiston-create/Crown-Thrones; mobile terrain PBR pipeline)"
def get(url):
 req=urllib.request.Request(url,headers={"User-Agent":UA})
 last=None
 for attempt in range(3):
  try:
   with urllib.request.urlopen(req,timeout=45) as r:return r.read()
  except Exception as exc:
   last=exc
   if attempt<2:time.sleep(3*(2**attempt))
 raise RuntimeError(f"Download failed after retries: {url}: {last}")
def jsonget(url):return json.loads(get(url).decode("utf-8"))
def save(url,path):
 data=get(url)
 if len(data)<1024:raise RuntimeError("Small texture download: "+url)
 path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(data)
 return {"file":str(path),"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}
def polyhaven(root):
 assets=jsonget("https://api.polyhaven.com/assets?type=textures")
 preferred=["rocky_terrain_02","rock_ground_02","aerial_rocks_02","rocky_terrain_01"]
 aid=next((x for x in preferred if x in assets),None)
 if not aid:
  scored=[]
  for key,val in assets.items():
   words=(key+" "+val.get("name","")+" "+" ".join(val.get("tags",[]))).lower()
   score=sum(w in words for w in ("rock","stone","terrain","cliff","mountain"))
   if score>=2:scored.append((score,key))
  if not scored:raise RuntimeError("Poly Haven has no rock terrain material")
  aid=sorted(scored,reverse=True)[0][1]
 files=jsonget("https://api.polyhaven.com/files/"+urllib.parse.quote(aid))
 def pick_map(aliases):
  for alias in aliases:
   node=next((v for k,v in files.items() if k.lower()==alias.lower()),None)
   if not isinstance(node,dict):continue
   for res in ("1k","2k"):
    for fmt in ("jpg","png"):
     item=node.get(res,{}).get(fmt)
     if isinstance(item,dict) and item.get("url"):return item
  return None
 out=[]
 for aliases,name in ((("Diffuse","diff","Color","albedo"),"rock_albedo"),
                      (("nor_gl","Normal","normal"),"rock_normal"),
                      (("Rough","rough","Roughness"),"rock_roughness")):
  item=pick_map(aliases)
  if item:
   ext=Path(urllib.parse.urlparse(item["url"]).path).suffix or ".jpg"
   out.append(save(item["url"],root/"PolyHaven"/(name+ext)))
 if not any("rock_albedo" in x["file"] for x in out):raise RuntimeError("Poly Haven albedo map missing")
 return {"provider":"Poly Haven","assetId":aid,"license":"CC0 1.0","files":out}
def _ambient_zip(root, archive, asset_id, title=None):
 out=[]
 mapping={"_Color.":"ground_albedo","_NormalGL.":"ground_normal","_Roughness.":"ground_roughness"}
 with zipfile.ZipFile(io.BytesIO(archive)) as z:
  for name in z.namelist():
   base=Path(name).name
   for suffix,target in mapping.items():
    if suffix.lower() in base.lower():
     raw=z.read(name);path=root/"ambientCG"/(target+(Path(base).suffix or ".jpg"))
     path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw)
     out.append({"file":str(path),"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()});break
 if not any("ground_albedo" in x["file"] for x in out):raise RuntimeError("ambientCG Color map missing")
 return {"provider":"ambientCG","assetId":asset_id,"title":title,"license":"CC0 1.0","status":"downloaded","files":out}

def ambient(root):
 errors=[]
 q=urllib.parse.urlencode({"type":"material","q":"rock","limit":30,"include":"title,downloads"})
 try:
  data=jsonget("https://ambientcg.com/api/v3/assets?"+q)
  assets=data.get("assets",[])
  chosen=next((x for x in assets if any(d.get("attributes")=="1K-JPG" for d in x.get("downloads",[]))),None)
  if chosen:
   link=next(d["url"] for d in chosen["downloads"] if d.get("attributes")=="1K-JPG")
   return _ambient_zip(root,get(link),chosen.get("id"),chosen.get("title"))
  errors.append("ambientCG API returned no 1K-JPG rock material")
 except Exception as exc:
  errors.append("ambientCG API: "+str(exc))
 for asset_id in ("Rock035","Ground037"):
  try:
   return _ambient_zip(root,get("https://ambientcg.com/get?file="+asset_id+"_1K-JPG.zip"),asset_id)
  except Exception as exc:
   errors.append(asset_id+": "+str(exc))
 rock_albedo=next((p for p in (root/"PolyHaven").glob("rock_albedo.*")),None)
 rock_rough=next((p for p in (root/"PolyHaven").glob("rock_roughness.*")),None)
 if rock_albedo is None or rock_rough is None:
  raise RuntimeError("ambientCG unavailable and Poly Haven fallback maps are missing: "+" | ".join(errors))
 ground=root/"ambientCG";ground.mkdir(parents=True,exist_ok=True)
 albedo=ground/("ground_albedo"+rock_albedo.suffix);rough=ground/("ground_roughness"+rock_rough.suffix)
 shutil.copyfile(rock_albedo,albedo);shutil.copyfile(rock_rough,rough)
 (ground/"AMBIENTCG_UNAVAILABLE.txt").write_text(
  "ambientCG API/CDN unavailable. Ground maps are CC0 Poly Haven fallbacks.\n"+
  "\n".join(errors)+"\n",encoding="utf-8")
 return {"provider":"ambientCG","status":"unavailable","fallbackProvider":"Poly Haven",
  "license":"CC0 1.0","reason":" | ".join(errors),
  "files":[{"file":str(albedo),"bytes":albedo.stat().st_size},
           {"file":str(rough),"bytes":rough.stat().st_size}]}

def main():
 p=argparse.ArgumentParser();p.add_argument("--output",default="Assets/Regnaris/Art/CC0");a=p.parse_args()
 root=Path(a.output);assets=[];errors=[]
 for provider,fn in (("Poly Haven",polyhaven),("ambientCG",ambient)):
  try:assets.append(fn(root))
  except Exception as exc:errors.append({"provider":provider,"error":str(exc)})
 status="PASS" if len(assets)==2 else ("PARTIAL" if assets else "UNAVAILABLE")
 report={"schemaVersion":1,"attribution":"CC0 PBR materials from Poly Haven and ambientCG",
  "status":status,"assets":assets,"providerErrors":errors,
  "fallback":"Unity retains its built-in procedural terrain material if no CC0 provider is reachable."}
 root.mkdir(parents=True,exist_ok=True);(root/"cc0-materials.json").write_text(json.dumps(report,indent=2)+"\n")
 print("REGNARIS_CC0_MATERIALS="+status);print(json.dumps(report,indent=2))
if __name__=="__main__":main()
