#!/usr/bin/env python3
"""Download the GLWD v2 global combined-class GeoTIFF package."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.request
import zlib
import zipfile
from pathlib import Path, PurePosixPath

ARTICLE_ID = 28519994
API_URL = f"https://api.figshare.com/v2/articles/{ARTICLE_ID}"
ATTRIBUTION = (
    "Lehner, B., Anand, M., Fluet-Chouinard, E., Tan, F., Aires, F., Allen, G.H., "
    "Bousquet, P., Canadell, J.G., Davidson, N., Ding, M., Finlayson, C.M., "
    "Gumbricht, T., Hilarides, L., Hugelius, G., Jackson, R.B., Korver, M.C., "
    "Liu, L., McIntyre, P.B., Matthews, E., Nagy, S., Olefeldt, J., Pavelsky, T.M., "
    "Pekel, J.-F., Poulter, B., Prigent, C., Wang, J., Worthington, T.A., "
    "Yamazaki, D., Zhang, X., and Thieme, M. (2025). Mapping the world's inland "
    "surface waters: an upgrade to the Global Lakes and Wetlands Database (GLWD v2). "
    "Earth System Science Data, 17, 2277-2329. "
    "https://doi.org/10.5194/essd-17-2277-2025"
)
CLASS_POLICY = {
    "01": "freshwater lake; natural water",
    "02": "saline lake; natural water",
    "03": "reservoir; excluded",
    "04": "large river; natural water",
    "05": "large estuarine river; natural water",
    "06": "other permanent waterbody; excluded pending source-specific validation",
    "07": "small streams; natural water",
    "08-27": "natural lacustrine, riverine, palustrine, ephemeral, and peatland wetlands",
    "28": "mangrove; natural mangrove",
    "29-31": "saltmarsh, river delta, and other coastal wetland; natural wetland",
    "32": "salt pan, saline/brackish wetland; excluded pending natural-only validation",
    "33": "rice paddies; excluded",
}


def hash_file(path: Path) -> tuple[str, str]:
    sha256 = hashlib.sha256()
    md5 = hashlib.md5()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            sha256.update(chunk)
            md5.update(chunk)
    return sha256.hexdigest(), md5.hexdigest()


def get_article() -> dict[str, object]:
    request = urllib.request.Request(
        API_URL,
        headers={"User-Agent": "REGNARIS-geodata/1.0"},
    )
    with urllib.request.urlopen(request, timeout=90) as response:
        return json.loads(response.read().decode("utf-8"))


def select_combined_geotiff_file(article: dict[str, object]) -> dict[str, object]:
    files = article.get("files", [])
    if not isinstance(files, list):
        raise RuntimeError("Figshare article response has no file list")

    candidates = []
    for item in files:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name", "")).lower()
        is_geotiff = "geotiff" in name or "_tif" in name
        if "combined_classes" in name and is_geotiff and name.endswith(".zip"):
            candidates.append(item)

    if len(candidates) != 1:
        names = [str(item.get("name", "")) for item in files if isinstance(item, dict)]
        raise RuntimeError(
            "Could not select one GLWD combined-class GeoTIFF archive. "
            f"Candidates={len(candidates)}. Available files={names}"
        )
    return candidates[0]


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
                    if expected_size and received % (128 * 1024 * 1024) < len(chunk):
                        print(
                            f"Downloaded {received:,}/{expected_size:,} GLWD bytes",
                            flush=True,
                        )
        if expected_size and received != expected_size:
            raise IOError(
                f"short GLWD download: {received} of {expected_size} bytes"
            )
        temporary.replace(destination)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise


def extract_main_class(archive_path: Path, output: Path) -> Path:
    with zipfile.ZipFile(archive_path) as archive:
        candidates = [
            item for item in archive.infolist()
            if item.filename.lower().endswith((".tif", ".tiff"))
            and "main_class" in PurePosixPath(item.filename).name.lower()
            and "50pct" not in PurePosixPath(item.filename).name.lower()
        ]
        if len(candidates) != 1:
            raise RuntimeError(
                "Expected one GLWD main_class GeoTIFF; found "
                + ", ".join(item.filename for item in candidates)
            )

        info = candidates[0]
        if info.file_size <= 0:
            raise RuntimeError("GLWD main-class GeoTIFF has an invalid size")
        destination = output / "GLWD_v2_0_main_class.tif"
        if destination.is_file() and destination.stat().st_size == info.file_size:
            checksum = 0
            with destination.open("rb") as cached:
                for chunk in iter(lambda: cached.read(8 * 1024 * 1024), b""):
                    checksum = zlib.crc32(chunk, checksum)
            if checksum & 0xFFFFFFFF == info.CRC:
                return destination
        temporary = destination.with_suffix(".tif.part")
        with archive.open(info) as source, temporary.open("wb") as target:
            copied = 0
            while True:
                chunk = source.read(8 * 1024 * 1024)
                if not chunk:
                    break
                target.write(chunk)
                copied += len(chunk)
        if copied != info.file_size:
            temporary.unlink(missing_ok=True)
            raise IOError("extracted GLWD main-class raster has the wrong size")
        temporary.replace(destination)
        return destination


def build(args: argparse.Namespace) -> Path:
    output = Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    article = get_article()
    file_info = select_combined_geotiff_file(article)
    archive_path = output / str(file_info["name"])
    expected_size = int(file_info.get("size", 0))
    download_url = str(file_info["download_url"])

    if not archive_path.is_file() or (
        expected_size and archive_path.stat().st_size != expected_size
    ):
        download_file(download_url, archive_path, expected_size)

    archive_sha256, archive_md5 = hash_file(archive_path)
    expected_md5 = str(file_info.get("computed_md5", "")).lower()
    if expected_md5 and archive_md5.lower() != expected_md5:
        raise IOError("GLWD archive MD5 does not match the Figshare record")
    raster_path = extract_main_class(archive_path, output)
    raster_sha256, _ = hash_file(raster_path)

    manifest = {
        "schemaVersion": 1,
        "datasetId": "glwd-v2-0-main-class",
        "sourceDataset": "Global Lakes and Wetlands Database version 2.0",
        "sourceYear": 2020,
        "sourcePeriod": "1990-2020",
        "sourceDoi": "10.6084/m9.figshare.28519994",
        "sourceUrl": "https://figshare.com/articles/dataset/Global_Lakes_and_Wetlands_Database_GLWD_version_2_0/28519994",
        "sourceLicense": "Creative Commons Attribution 4.0 International",
        "sourceLicenseUrl": "https://creativecommons.org/licenses/by/4.0/",
        "sourceAttribution": ATTRIBUTION,
        "resolutionArcSeconds": 15,
        "coverage": "180W to 180E; 56S to 84N; Antarctica excluded",
        "classPolicy": CLASS_POLICY,
        "archive": {
            "name": archive_path.name,
            "size": archive_path.stat().st_size,
            "sha256": archive_sha256,
            "md5": archive_md5,
        },
        "tiles": [{
            "path": raster_path.name,
            "size": raster_path.stat().st_size,
            "sha256": raster_sha256,
        }],
    }
    manifest_path = output / "glwd-source-manifest.json"
    temporary_manifest = output / "glwd-source-manifest.json.tmp"
    temporary_manifest.write_text(
        json.dumps(manifest, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary_manifest.replace(manifest_path)
    print(f"GLWD v2 source ready: {manifest_path}")
    return manifest_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    return parser.parse_args()


def main() -> int:
    try:
        manifest = build(parse_args())
    except Exception as exc:
        print(f"GLWD download failed: {exc}", file=sys.stderr)
        return 1
    print(f"GLWD source complete: {manifest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
