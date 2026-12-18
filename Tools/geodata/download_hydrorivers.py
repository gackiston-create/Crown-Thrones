#!/usr/bin/env python3
"""Download and safely extract the global HydroRIVERS v1 Shapefile."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath

SOURCE_URL = "https://data.hydrosheds.org/file/HydroRIVERS/HydroRIVERS_v10_shp.zip"
ATTRIBUTION = (
    "Lehner, B., Grill G. (2013): Global river hydrography and network routing: "
    "baseline data and new approaches to study the world's large rivers globally. "
    "Hydrological Processes, 27(15): 2171–2186. Data: HydroRIVERS v1.0, HydroSHEDS."
)
ALLOWED_EXTENSIONS = {".shp", ".shx", ".dbf", ".prj", ".cpg"}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def safe_extract_shapefile_bundle(archive_path: Path, output: Path) -> list[Path]:
    output.mkdir(parents=True, exist_ok=True)
    extracted: list[Path] = []
    root = output.resolve()

    with zipfile.ZipFile(archive_path) as archive:
        corrupt = archive.testzip()
        if corrupt:
            raise IOError(f"HydroRIVERS archive has a corrupt member: {corrupt}")

        for member in archive.infolist():
            if member.is_dir():
                continue
            relative = PurePosixPath(member.filename)
            if relative.is_absolute() or any(
                part in {"", ".", ".."} for part in relative.parts
            ):
                raise ValueError(f"unsafe archive member path: {member.filename}")

            if Path(member.filename).suffix.lower() not in ALLOWED_EXTENSIONS:
                continue

            destination = (root / Path(*relative.parts)).resolve()
            if root not in destination.parents:
                raise ValueError(f"archive member escapes output directory: {member.filename}")

            destination.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(member) as source, destination.open("wb") as target:
                while True:
                    chunk = source.read(1024 * 1024)
                    if not chunk:
                        break
                    target.write(chunk)
            extracted.append(destination)

    shapefiles = [path for path in extracted if path.suffix.lower() == ".shp"]
    if not shapefiles:
        raise RuntimeError("HydroRIVERS archive contains no Shapefile")
    for shapefile in shapefiles:
        required = [shapefile.with_suffix(ext) for ext in (".shx", ".dbf", ".prj")]
        missing = [path.name for path in required if not path.is_file()]
        if missing:
            raise RuntimeError(
                f"HydroRIVERS Shapefile bundle is incomplete: {', '.join(missing)}"
            )
    return shapefiles


def build(args: argparse.Namespace) -> Path:
    output = Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    archive_path = output / "HydroRIVERS_v10_shp.zip"
    temporary = archive_path.with_suffix(".zip.part")

    request = urllib.request.Request(
        SOURCE_URL,
        method="HEAD",
        headers={"User-Agent": "REGNARIS-geodata/1.0"},
    )
    with urllib.request.urlopen(request, timeout=90) as response:
        expected_size = int(response.headers.get("Content-Length", "0"))
        etag = response.headers.get("ETag", "").strip('"')
    if expected_size <= 0:
        raise RuntimeError("HydroRIVERS source did not provide a valid file size")

    if not archive_path.is_file() or archive_path.stat().st_size != expected_size:
        download = urllib.request.Request(
            SOURCE_URL,
            headers={"User-Agent": "REGNARIS-geodata/1.0"},
        )
        received = 0
        try:
            with urllib.request.urlopen(download, timeout=180) as response:
                with temporary.open("wb") as stream:
                    while True:
                        chunk = response.read(4 * 1024 * 1024)
                        if not chunk:
                            break
                        stream.write(chunk)
                        received += len(chunk)
            if received != expected_size:
                raise IOError(
                    f"short HydroRIVERS download: {received} of {expected_size} bytes"
                )
            temporary.replace(archive_path)
        except Exception:
            temporary.unlink(missing_ok=True)
            raise

    archive_sha = sha256_file(archive_path)
    shapefiles = safe_extract_shapefile_bundle(
        archive_path,
        output / "HydroRIVERS",
    )
    manifest = {
        "schemaVersion": 1,
        "datasetId": "hydrosheds-hydrorivers-v1",
        "sourceDataset": "HydroRIVERS v1.0",
        "sourceUrl": SOURCE_URL,
        "sourceLicense": "HydroSHEDS License Agreement; see official technical documentation",
        "sourceLicenseUrl": "https://www.hydrosheds.org/",
        "sourceAttribution": ATTRIBUTION,
        "coverage": "Global river network; catchment area >= 10 km2 or mean flow >= 0.1 m3/s",
        "archiveSize": archive_path.stat().st_size,
        "archiveEtag": etag,
        "archiveSha256": archive_sha,
        "shapefiles": [
            {
                "path": str(path.relative_to(output).as_posix()),
                "sha256": sha256_file(path),
            }
            for path in shapefiles
        ],
    }
    manifest_path = output / "hydrorivers-source-manifest.json"
    temporary_manifest = output / "hydrorivers-source-manifest.json.tmp"
    temporary_manifest.write_text(
        json.dumps(manifest, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary_manifest.replace(manifest_path)
    print(f"HydroRIVERS source ready: {manifest_path}")
    return manifest_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    return parser.parse_args()


def main() -> int:
    try:
        manifest = build(parse_args())
    except Exception as exc:
        print(f"HydroRIVERS download failed: {exc}", file=sys.stderr)
        return 1
    print(f"HydroRIVERS download complete: {manifest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
