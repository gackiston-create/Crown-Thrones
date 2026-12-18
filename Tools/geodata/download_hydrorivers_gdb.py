#!/usr/bin/env python3
"""Download the indexed global HydroRIVERS v1 File Geodatabase."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath

SOURCE_URL = "https://data.hydrosheds.org/file/HydroRIVERS/HydroRIVERS_v10.gdb.zip"
ATTRIBUTION = (
    "Lehner, B., Grill G. (2013). Global river hydrography and network routing: "
    "baseline data and new approaches to study the world's large river systems. "
    "Hydrological Processes, 27(15), 2171–2186. doi:10.1002/hyp.9740"
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def safe_extract_geodatabase(archive_path: Path, output: Path) -> Path:
    output.mkdir(parents=True, exist_ok=True)
    root = output.resolve()
    with zipfile.ZipFile(archive_path) as archive:
        corrupt = archive.testzip()
        if corrupt:
            raise IOError(f"HydroRIVERS archive has a corrupt member: {corrupt}")

        for member in archive.infolist():
            relative = PurePosixPath(member.filename)
            if relative.is_absolute() or any(
                part in {"", ".", ".."} for part in relative.parts
            ):
                raise ValueError(f"unsafe archive member path: {member.filename}")
            destination = (root / Path(*relative.parts)).resolve()
            if destination != root and root not in destination.parents:
                raise ValueError(
                    f"archive member escapes output directory: {member.filename}"
                )
            if member.is_dir():
                destination.mkdir(parents=True, exist_ok=True)
                continue
            destination.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(member) as source, destination.open("wb") as target:
                while True:
                    chunk = source.read(4 * 1024 * 1024)
                    if not chunk:
                        break
                    target.write(chunk)

    tables = list(root.rglob("*.gdbtable"))
    if not tables:
        raise RuntimeError("HydroRIVERS archive contains no File Geodatabase tables")
    gdb_directories = sorted({path.parent for path in tables})
    if len(gdb_directories) != 1:
        raise RuntimeError(
            "HydroRIVERS archive must contain exactly one File Geodatabase"
        )
    return gdb_directories[0]


def build(args: argparse.Namespace) -> Path:
    output = Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    archive_path = output / "HydroRIVERS_v10.gdb.zip"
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
    geodatabase_root = output / "HydroRIVERS"
    existing_tables = list(geodatabase_root.rglob("*.gdbtable"))
    if existing_tables:
        geodatabase = existing_tables[0].parent
    else:
        geodatabase = safe_extract_geodatabase(
            archive_path,
            geodatabase_root,
        )

    try:
        import fiona
        layers = fiona.listlayers(str(geodatabase))
    except Exception as exc:
        raise RuntimeError(
            f"Fiona cannot read the extracted HydroRIVERS geodatabase: {exc}"
        ) from exc
    if not layers:
        raise RuntimeError("HydroRIVERS geodatabase contains no vector layers")

    manifest = {
        "schemaVersion": 1,
        "datasetId": "hydrosheds-hydrorivers-v1",
        "sourceDataset": "HydroRIVERS v1.0",
        "sourceUrl": SOURCE_URL,
        "sourceLicense": "HydroSHEDS License Agreement",
        "sourceLicenseUrl": "https://data.hydrosheds.org/file/technical-documentation/HydroSHEDS_TechDoc_v1_4.pdf",
        "sourceAttribution": ATTRIBUTION,
        "coverage": "Global river network; catchment area >= 10 km2 or mean flow >= 0.1 m3/s",
        "archiveSize": archive_path.stat().st_size,
        "archiveEtag": etag,
        "archiveSha256": archive_sha,
        "geodatabasePath": str(geodatabase.relative_to(output).as_posix()),
        "layers": layers,
    }
    manifest_path = output / "hydrorivers-source-manifest.json"
    temporary_manifest = output / "hydrorivers-source-manifest.json.tmp"
    temporary_manifest.write_text(
        json.dumps(manifest, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary_manifest.replace(manifest_path)
    print(f"HydroRIVERS geodatabase ready: {geodatabase}")
    return manifest_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    return parser.parse_args()


def main() -> int:
    try:
        manifest = build(parse_args())
    except Exception as exc:
        print(f"HydroRIVERS geodatabase download failed: {exc}", file=sys.stderr)
        return 1
    print(f"HydroRIVERS download complete: {manifest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
