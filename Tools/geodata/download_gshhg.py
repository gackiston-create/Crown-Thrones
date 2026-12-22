#!/usr/bin/env python3
"""Acquire the GSHHG v2.3.7 polygon hierarchy used for natural land/water topology.

Only L1-L5 natural shoreline polygons are extracted; L5 selects the Antarctic ice-front boundary. Political borders and
human-made features are never imported into REGNARIS.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import urllib.request
import zipfile
from pathlib import Path

URLS = (
    "https://github.com/GenericMappingTools/gshhg-gmt/releases/download/2.3.7/gshhg-shp-2.3.7.zip",
    "https://www.soest.hawaii.edu/pwessel/gshhg/gshhg-shp-2.3.7.zip",
)
EXPECTED_ARCHIVE_SHA256 = "8dbbe7e071e77e9e75f2d639239099ebca8d5c16d6a07df8169729d49f15cf41"
ARCHIVE_NAME = "gshhg-shp-2.3.7.zip"
PREFIX = "GSHHS_shp/f/GSHHS_f_L"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def acquire(output: Path, overwrite: bool = False) -> Path:
    output.mkdir(parents=True, exist_ok=True)
    archive = output / ARCHIVE_NAME
    selected_url = URLS[0]
    existing_manifest = output / "gshhg-source-manifest.json"
    if archive.exists() and not overwrite and existing_manifest.is_file():
        try:
            previous = json.loads(existing_manifest.read_text(encoding="utf-8"))
            selected_url = previous.get("archiveUrl", URLS[0])
        except (OSError, json.JSONDecodeError, AttributeError):
            selected_url = URLS[0]
    if not archive.exists() or overwrite:
        temporary = archive.with_suffix(archive.suffix + ".part")
        errors: list[str] = []
        for url in URLS:
            try:
                request = urllib.request.Request(
                    url, headers={"User-Agent": "REGNARIS-geodata-builder/1.0"}
                )
                with urllib.request.urlopen(request, timeout=180) as response:
                    if getattr(response, "status", 200) != 200:
                        raise RuntimeError(f"HTTP {response.status}")
                    with temporary.open("wb") as stream:
                        while chunk := response.read(1024 * 1024):
                            stream.write(chunk)
                downloaded_digest = sha256_file(temporary)
                if downloaded_digest.lower() != EXPECTED_ARCHIVE_SHA256:
                    raise RuntimeError("downloaded GSHHG archive failed the published SHA-256 check")
                with zipfile.ZipFile(temporary) as bundle:
                    bad_member = bundle.testzip()
                    if bad_member:
                        raise RuntimeError(f"ZIP CRC failure: {bad_member}")
                    names = set(bundle.namelist())
                    for level in range(1, 6):
                        required = f"{PREFIX}{level}.shp"
                        if required not in names:
                            raise RuntimeError(f"archive is missing {required}")
                temporary.replace(archive)
                selected_url = url
                break
            except Exception as exc:
                errors.append(f"{url}: {exc}")
                temporary.unlink(missing_ok=True)
        else:
            raise RuntimeError("Could not acquire GSHHG source: " + " | ".join(errors))

    digest = sha256_file(archive)
    if digest.lower() != EXPECTED_ARCHIVE_SHA256:
        raise RuntimeError(
            "GSHHG archive SHA-256 mismatch; expected the published 2.3.7 release checksum."
        )
    license_files = []
    with zipfile.ZipFile(archive) as bundle:
        names = set(bundle.namelist())
        for level in range(1, 6):
            stem = f"{PREFIX}{level}"
            for extension in (".shp", ".shx", ".dbf", ".prj"):
                member = stem + extension
                if member not in names:
                    raise RuntimeError(f"GSHHG archive is missing {member}")
                destination = output / f"GSHHS_f_L{level}{extension}"
                if not destination.exists() or overwrite:
                    destination.write_bytes(bundle.read(member))
        for member in sorted(names):
            base = Path(member).name.lower()
            if base in {"license", "license.txt", "copying", "copying.txt", "copying.lesser", "copying.lesser.txt", "readme", "readme.txt"}:
                destination = output / ("GSHHG_" + Path(member).name)
                destination.write_bytes(bundle.read(member))
                license_files.append(destination.name)

    metadata = {
        "datasetId": "gshhg-2.3.7-full-land-water-polygons",
        "version": "2.3.7",
        "resolution": "full",
        "source": "Global Self-consistent, Hierarchical, High-resolution Geography Database",
        "sourceUrl": "https://www.soest.hawaii.edu/pwessel/gshhg/",
        "archiveUrl": selected_url,
        "archiveSha256": digest,
        "coordinateReferenceSystem": "EPSG:4326",
        "levels": {
            "1": "land against ocean",
            "2": "lake against land",
            "3": "island in lake",
            "4": "pond on island",
            "5": "Antarctica ice-front (selected)",
            "6": "Antarctica grounding line (alternative; not selected)",
        },
        "license": "GNU Lesser General Public License (LGPL)",
        "licenseVersion": "not specified by NOAA landing page; see retained archive license/readme",
        "licenseFiles": license_files,
        "licenseSource": "https://www.ngdc.noaa.gov/mgg/shorelines/shorelines.html",
        "attribution": "Paul Wessel, SOEST, University of Hawaii; Walter H. F. Smith, NOAA",
        "humanMadeLayersImported": False,
        "archiveRetainedInDerivedArtifact": False,
    }
    (output / "gshhg-source-manifest.json").write_text(
        json.dumps(metadata, indent=2) + "\n", encoding="utf-8"
    )
    return output


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    try:
        result = acquire(args.output, args.overwrite)
    except Exception as exc:
        parser.exit(1, f"GSHHG acquisition failed: {exc}\n")
    print(f"GSHHG L1-L4 polygon source ready: {result}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
