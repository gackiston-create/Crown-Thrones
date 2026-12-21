#!/usr/bin/env python3
"""Render a border-free global natural-relief map from NOAA ETOPO 2022."""
from __future__ import annotations
import argparse, json, zipfile
from pathlib import Path
import numpy as np
import rasterio
from rasterio.enums import Resampling
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LightSource, Normalize

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--source",required=True)
    p.add_argument("--output",required=True)
    a=p.parse_args()
    src=Path(a.source); out=Path(a.output); out.mkdir(parents=True,exist_ok=True)
    with rasterio.open(src) as ds:
        # Keep a global, evenly sampled geographic overview; source is the
        # verified 60-arc-second NOAA ETOPO global DTM (land + bathymetry).
        dem=ds.read(1,out_shape=(361,721),resampling=Resampling.average).astype(np.float32)
        bounds=ds.bounds
        if bounds.left > -179.9 or bounds.right < 179.9 or bounds.bottom > -89.9 or bounds.top < 89.9:
            raise RuntimeError("The elevation source does not cover the whole world.")
    dem=np.nan_to_num(dem,nan=-6000.0)
    lon=np.linspace(-180,180,dem.shape[1],dtype=np.float32)
    lat=np.linspace(90,-90,dem.shape[0],dtype=np.float32)
    X,Y=np.meshgrid(lon,lat)
    # The in-game world is a continuous flat map surface. Relief is shown
    # without any political overlays, labels, borders, or country fills.
    norm=Normalize(vmin=-8200,vmax=5600)
    cmap=plt.get_cmap("gist_earth")
    light=LightSource(azdeg=315,altdeg=42)
    rgb=light.shade(dem,cmap=cmap,norm=norm,blend_mode="soft")
    fig,ax=plt.subplots(figsize=(18,9),dpi=140)
    ax.imshow(rgb,extent=(-180,180,-90,90),origin="upper",aspect="auto")
    ax.set_xlim(-180,180); ax.set_ylim(-90,90); ax.axis("off")
    fig.subplots_adjust(0,0,1,1)
    fig.savefig(out/"05_world_2d.png",dpi=140,bbox_inches="tight",pad_inches=0,facecolor="#101820")
    plt.close(fig)
    # Four camera bearings around the complete relief surface.
    # Mesh is downsampled further for reliable, repeatable CI rendering.
    step=2
    xx=X[::step,::step]; yy=Y[::step,::step]; zz=dem[::step,::step]*0.0018
    face=rgb[::step,::step,:]
    views=[("01_3d_northwest",28,34),("02_3d_northeast",118,34),
           ("03_3d_southeast",208,34),("04_3d_southwest",298,34)]
    for name,azim,elev in views:
        fig=plt.figure(figsize=(16,10),dpi=130)
        ax=fig.add_subplot(111,projection="3d")
        ax.plot_surface(xx,yy,zz,facecolors=face,rstride=1,cstride=1,
                        linewidth=0,antialiased=True,shade=True)
        ax.set_xlim(-180,180); ax.set_ylim(-90,90); ax.set_zlim(-15,12)
        ax.set_box_aspect((2.0,1.0,0.18))
        ax.view_init(elev=elev,azim=azim)
        ax.set_axis_off()
        ax.set_facecolor("#101820"); fig.patch.set_facecolor("#101820")
        fig.subplots_adjust(0,0,1,1)
        fig.savefig(out/(name+".png"),dpi=130,bbox_inches="tight",
                    pad_inches=0.04,facecolor="#101820")
        plt.close(fig)
    report={
      "source":"NOAA ETOPO 2022 60 Arc-Second Global Relief Model",
      "coverage":"global","surface":"natural land topography and ocean bathymetry",
      "political_boundaries":False,"country_labels":False,
      "outputs":["01_3d_northwest.png","02_3d_northeast.png",
                 "03_3d_southeast.png","04_3d_southwest.png","05_world_2d.png"],
      "sample_grid":[int(dem.shape[1]),int(dem.shape[0])],
      "vertical_visual_scale":0.0018
    }
    (out/"render-report.json").write_text(json.dumps(report,indent=2)+"\n")
    readme=("REGNARIS global natural terrain preview\n"
      "Five renders: four 3D camera bearings and one complete 2D world view.\n"
      "No political borders, country labels, or political overlays are present.\n"
      "Elevation source: NOAA ETOPO 2022 60-arc-second global relief, CC0 1.0.\n")
    (out/"README.txt").write_text(readme)
    archive=out.parent/"REGNARIS_Global_Map_Renders.zip"
    with zipfile.ZipFile(archive,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for f in sorted(out.iterdir()):
            if f.is_file(): z.write(f,f.name)
    with zipfile.ZipFile(archive) as z:
        bad=z.testzip()
        if bad: raise RuntimeError("ZIP verification failed: "+bad)
        if len([n for n in z.namelist() if n.endswith(".png")]) != 5:
            raise RuntimeError("ZIP does not contain exactly five PNG renders.")
    print("GLOBAL_MAP_RENDER_PASS=1")
    print("POLITICAL_OVERLAYS=0")
    print("PNG_RENDER_COUNT=5")
    print(f"ZIP_BYTES={archive.stat().st_size}")
if __name__=="__main__": main()
