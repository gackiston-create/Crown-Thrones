#!/usr/bin/env python3
"""Download the global 100 m natural forest-management classification."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

RECORD_ID = "20396072"
API_URL = f"https://zenodo.org/api/records/{RECORD_ID}"
FILE_NAME = "global_forest_management_2020_100m_v1.tif"
ATTRIBUTION = (
    "De Keersmaecker, W., Zanaga, D., Van De Kerchove, R., Fritz, S., "
    "Schepaschenko, D., Duerauer, M., Yashchun, O., Romanchuk, Z., See, L., "
    "Lesiv, M., Carter, S., and Goldman, E. (2026). Global Forest Management "
    "Type Map at 100m Resolution for 2020. Zenodo. "
    "https://doi.org/10.5281/zenodo.20396072"
)
CLASS_POLICY = {
    "0": "no tree cover",
    "11": "naturally regenerating unmanaged forest; accepted",
    "20": "managed naturally regenerated forest; excluded",
    "31": "planted forest; excluded",
    "32": "plantation forest; excluded",
    "33": "rubber plantation; excluded",
    "40": "oil palm plantation; excluded",
    "50": "tree crops; excluded",
    "53": "agroforestry; excluded",
    "100": "other trees including urban trees; excluded",
}


def hash_file(path: Path) -> tuple[str, str]:
    sha256 = hashlib.sha256()
    md5 = hashlib.md5()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            sha256.update(chunk)
            md5.update(chunk)
    return sha256.hexdigest(), md5.hexdigest()


def get_record_file() -> dict[str, object]:
    request = urllib.request.Request(
        API_URL,
        headers={"User-Agent": "REGNARIS-geodata/1.0"},
    )
    with urllib.request.urlopen(request, timeout=90) as response:
        record = json.loads(response.read().decode("utf-8"))

    for item in record.get("files", []):
        if item.get("key") == FILE_NAME:
            return item
    raise RuntimeError(f"Zenodo record {RECORD_ID} does not contain {FILE_NAME}")


def download_file(url: str, destination: Path, expected_size: int) -> None:
    temporary = destination.with_suffix(destination.suffix + ".part")
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "REGNARIS-geodata/1.0"},
    )
    received = 0
    try:
        with urllib.request.urlopen(request, timeout=300) as response:
            with temporary.open("wb") as stream:
                while True:
                    chunk = response.read(8 * 1024 * 1024)
                    if not chunk:
                        break
                    stream.write(chunk)
                    received += len(chunk)
                    if received % (128 * 1024 * 1024) < len(chunk):
                        print(
                            f"Downloaded {received:,}/{expected_size:,} bytes",
                            flush=True,
                        )
        if received != expected_size:
            raise IOError(
                f"short forest-management download: {received} of {expected_size} bytes"
            )
        temporary.replace(destination)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise


def build(args: argparse.Namespace) -> Path:
    output = Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    metadata = get_record_file()
    expected_size = int(metadata["size"])
    expected_md5 = str(metadata["checksum"]).removeprefix("md5:")
    download_url = (
        f"https://zenodo.org/records/{RECORD_ID}/files/{FILE_NAME}?download=1"
    )
    raster_path = output / FILE_NAME

    if not raster_path.is_file() or raster_path.stat().st_size != expected_size:
        download_file(download_url, raster_path, expected_size)

    sha256, md5 = hash_file(raster_path)
    if md5.lower() != expected_md5.lower():
        raise IOError("forest-management source MD5 does not match the Zenodo record")

    manifest = {
        "schemaVersion": 1,
        "datasetId": "global-forest-management-2020-100m-v1",
        "sourceDataset": "Global Forest Management Type Map at 100m Resolution for 2020",
        "sourceYear": 2020,
        "sourceDoi": "10.5281/zenodo.20396072",
        "sourceUrl": f"https://zenodo.org/records/{RECORD_ID}",
        "sourceLicense": "Creative Commons Attribution 4.0 International",
        "sourceAttribution": ATTRIBUTION,
        "sourceResolutionMetres": 100,
        "acceptedForestClass": 11,
        "classPolicy": CLASS_POLICY,
        "tiles": [{
            "path": FILE_NAME,
            "size": raster_path.stat().st_size,
            "md5": md5,
            "sha256": sha256,
        }],
    }
    manifest_path = output / "forest-management-source-manifest.json"
    temporary_manifest = output / "forest-management-source-manifest.json.tmp"
    temporary_manifest.write_text(
        json.dumps(manifest, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary_manifest.replace(manifest_path)
    print(f"Natural forest-management source ready: {manifest_path}")
    return manifest_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    return parser.parse_args()


def main() -> int:
    try:
        manifest = build(parse_args())
    except Exception as exc:
        print(f"Forest-management download failed: {exc}", file=sys.stderr)
        return 1
    print(f"Forest-management source complete: {manifest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
