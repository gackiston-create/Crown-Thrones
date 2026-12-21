#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
fail(){ echo "DOCTOR_FAIL: $*" >&2; exit 1; }
need(){ command -v "$1" >/dev/null 2>&1 || fail "missing command: $1"; }
for cmd in python3 blender ffmpeg identify node npm gltf-transform; do need "$cmd"; done
python3 --version
blender --version | head -n 1
ffmpeg -version | head -n 1
identify -version | head -n 1
node --version
npm --version
gltf-transform --version
python3 - <<'PY'
import boto3, fiona, numpy, rasterio
print('REGNARIS_GEODATA_IMPORTS=PASS', 'numpy='+numpy.__version__, 'rasterio='+rasterio.__version__, 'fiona='+fiona.__version__, 'boto3='+boto3.__version__)
PY
python3 - <<'PY'
import importlib
for name in ('PIL','cv2','skimage','trimesh','pymeshlab','pyoidn','lpips','torch','torchvision'):
    m=importlib.import_module(name)
    print('REGNARIS_GRAPHICS_IMPORT=PASS', name, getattr(m,'__version__','available'))
PY
mkdir -p BuildData/Doctor
REGNARIS_DOCTOR_OUTPUT="$ROOT/BuildData/Doctor" blender --background --factory-startup --python Tools/ci/blender_doctor.py
ffmpeg -y -hide_banner -loglevel error -f lavfi -i color=c=black:s=64x64:d=0.1 -frames:v 1 BuildData/Doctor/doctor.mp4
ffmpeg -y -hide_banner -loglevel error -i BuildData/Doctor/doctor.mp4 -frames:v 1 BuildData/Doctor/doctor.png
identify BuildData/Doctor/doctor.png >/dev/null
node -e "const p=require('child_process').execFileSync('npm',['root','-g'],{encoding:'utf8'}).trim();require.resolve('gltf-validator',{paths:[p]});console.log('REGNARIS_GLTF_VALIDATOR=PASS')"
node -e "const p=require('child_process').execFileSync('npm',['root','-g'],{encoding:'utf8'}).trim();require.resolve('@gltf-transform/cli',{paths:[p]});console.log('REGNARIS_GLTF_TRANSFORM=PASS')"
gltf-transform inspect BuildData/Doctor/regnaris_doctor.glb >/dev/null
python3 -m unittest discover -s Tools/geodata/tests -v
python3 -m unittest discover -s Tools/ci/tests -v
python3 Tools/geodata/validate_manifest.py Data/Manifests/world-terrain.json
python3 Tools/ci/validate_project.py
python3 Tools/ci/validate_natural_only.py
echo "REGNARIS_DOCTOR=PASS"
