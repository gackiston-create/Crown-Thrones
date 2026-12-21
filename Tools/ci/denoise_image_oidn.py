#!/usr/bin/env python3
"""Denoise a Blender-rendered RGB image with Intel Open Image Denoise."""
from __future__ import annotations
import argparse
from pathlib import Path
import numpy as np
from PIL import Image
import pyoidn

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--input",required=True)
    parser.add_argument("--output",required=True)
    args=parser.parse_args()
    source=Path(args.input)
    if not source.is_file():raise FileNotFoundError(source)
    with Image.open(source) as image:
        color=np.asarray(image.convert("RGB"),dtype=np.float32)/255.0
    result=np.zeros_like(color,dtype=np.float32)
    device=pyoidn.Device();device.commit()
    flt=pyoidn.Filter(device,"RT")
    flt.set_image(pyoidn.OIDN_IMAGE_COLOR,np.ascontiguousarray(color),pyoidn.OIDN_FORMAT_FLOAT3)
    flt.set_image(pyoidn.OIDN_IMAGE_OUTPUT,result,pyoidn.OIDN_FORMAT_FLOAT3)
    flt.commit();flt.execute()
    error=device.get_error()
    if error is not None:raise RuntimeError(f"OpenImageDenoise error: {error}")
    output=Path(args.output);output.parent.mkdir(parents=True,exist_ok=True)
    Image.fromarray(np.uint8(np.clip(result*255.0,0,255))).save(output)
    flt.release();device.release()
    if not output.is_file() or output.stat().st_size<1024:raise RuntimeError("OIDN output missing/empty")
    print(f"REGNARIS_OIDN_DENOISE=PASS input={source} output={output} size={color.shape[1]}x{color.shape[0]}")
if __name__=="__main__":main()
