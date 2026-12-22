#!/usr/bin/env bash
set -euo pipefail
MODE="${1:---install}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"
if [[ "$MODE" == "--ci-geodata" ]]; then
  python3 -m pip install -r Tools/geodata/requirements.txt
  python3 -m pip check
  python3 - <<'PY'
import boto3, fiona, geopandas, numpy, rasterio, shapely
from PIL import Image
print("REGNARIS_GEODATA_ENVIRONMENT_READY=PASS")
for name, value in [("numpy", numpy.__version__), ("rasterio", rasterio.__version__), ("fiona", fiona.__version__), ("geopandas", geopandas.__version__), ("shapely", shapely.__version__), ("boto3", boto3.__version__), ("Pillow", Image.__version__)]:
    print(name + "=" + str(value))
PY
  exit 0
fi
case "$MODE" in --install|--ci|--ci-geodata|--check) ;; *) echo "Usage: $0 [--install|--ci|--check]" >&2; exit 2;; esac
if [[ "$MODE" != "--check" ]]; then
  SUDO=(); [[ "$(id -u)" -eq 0 ]] || SUDO=(sudo)
  command -v apt-get >/dev/null || { echo "Ubuntu/Debian required" >&2; exit 3; }
  "${SUDO[@]}" apt-get update -qq
  "${SUDO[@]}" apt-get install -y --no-install-recommends blender=4.0.2+dfsg-1ubuntu8 ffmpeg=7:6.1.1-3ubuntu5 imagemagick=8:6.9.12.98+dfsg1-5.2build2 nodejs=18.19.1+dfsg-6ubuntu5 npm=9.2.0~ds1-2 libopengl0 libgl1 libegl1 libegl-mesa0
  python3 -m pip install --upgrade pip
  python3 -m pip install -r Tools/geodata/requirements.txt
  python3 -m pip install -r Tools/requirements/graphics.txt --extra-index-url https://download.pytorch.org/whl/cpu
  python3 -m pip check
  "${SUDO[@]}" npm install --global gltf-validator@2.0.0-dev.3.10 @gltf-transform/cli@4.2.1
fi
for binary in python3 blender ffmpeg identify node npm gltf-transform; do command -v "$binary" >/dev/null || { echo "Missing required tool: $binary" >&2; exit 10; }; done
python3 - <<'PY'
import boto3, fiona, numpy, rasterio, cv2, lpips, pyoidn, skimage, torch, torchvision, trimesh, pymeshlab
from PIL import Image
print("REGNARIS_SETUP_IMPORTS=PASS")
for name, value in [("numpy",numpy.__version__),("rasterio",rasterio.__version__),("fiona",fiona.__version__),("boto3",boto3.__version__),("opencv",cv2.__version__),("pillow",Image.__version__),("scikit-image",skimage.__version__),("torch",torch.__version__),("torchvision",torchvision.__version__),("trimesh",trimesh.__version__),("pymeshlab",pymeshlab.__version__ if hasattr(pymeshlab,"__version__") else "imported"),("pyoidn",pyoidn.__version__ if hasattr(pyoidn,"__version__") else "imported"),("lpips",lpips.__version__ if hasattr(lpips,"__version__") else "imported")]:
 print(name+"="+str(value))
PY
blender --background --factory-startup --python-expr "import bpy; print('REGNARIS_SETUP_BLENDER='+bpy.app.version_string)"
ffmpeg -version | head -n 1
identify -version | head -n 1
node --version
npm --version
gltf-transform --version
echo "REGNARIS_GRAPHICS_ENVIRONMENT_READY=PASS"
