#!/usr/bin/env bash
set -euo pipefail
MODE="--install"
if [[ "$#" -gt 0 ]]; then MODE="$1"; fi
if [[ "$MODE" != "--install" && "$MODE" != "--ci" && "$MODE" != "--check" ]]; then
  echo "Usage: $0 [--install|--ci|--check]" >&2
  exit 2
fi
if [[ "$MODE" != "--check" ]]; then
  if [[ "$(id -u)" -eq 0 ]]; then SUDO=; else SUDO=sudo; fi
  command -v apt-get >/dev/null 2>&1 || { echo "Debian/Ubuntu only" >&2; exit 3; }
  $SUDO apt-get update -qq
  $SUDO apt-get install -y --no-install-recommends blender ffmpeg imagemagick python3-numpy libopengl0 libgl1 libegl1 libegl-mesa0
  python -m pip install --upgrade pip
  python -m pip install numpy pillow opencv-python-headless scikit-image trimesh pymeshlab
  python -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
  python -m pip install lpips pyoidn
  python -m pip check
  if ! command -v npm >/dev/null 2>&1; then
    $SUDO apt-get install -y --no-install-recommends nodejs npm
  fi
  $SUDO npm install --global gltf-validator @gltf-transform/cli
fi
for binary in blender ffmpeg identify node npm gltf-transform; do
  command -v "$binary" >/dev/null 2>&1 || { echo "Required graphics tool missing: $binary" >&2; exit 10; }
done
python - <<'PY'
import cv2, lpips, numpy, PIL, pyoidn, skimage, torch, torchvision, trimesh
from importlib.metadata import version
print("REGNARIS_SETUP_IMPORTS=PASS")
print("numpy=" + numpy.__version__)
print("pillow=" + PIL.__version__)
print("opencv=" + cv2.__version__)
print("scikit_image=" + skimage.__version__)
print("torch=" + torch.__version__)
print("trimesh=" + trimesh.__version__)
print("pymeshlab=" + version("pymeshlab"))
print("pyoidn=" + version("pyoidn"))
print("lpips=" + version("lpips"))
print("torchvision=" + torchvision.__version__)
PY
blender --background --factory-startup --python-expr "import bpy; print('REGNARIS_SETUP_BLENDER=' + bpy.app.version_string)"
ffmpeg -version | head -n 1
identify -version | head -n 1
node --version
npm --version
node -e "const root=require('child_process').execFileSync('npm',['root','-g'],{encoding:'utf8'}).trim(); require.resolve('gltf-validator',{paths:[root]}); console.log('REGNARIS_GLTF_VALIDATOR=PASS')"
gltf-transform --version
echo "REGNARIS_NOTE_NODE_WRANGLER=NOT_REQUIRED (interactive node-graph convenience; materials are authored by scripts)"
echo "REGNARIS_GRAPHICS_ENVIRONMENT_READY=PASS"
