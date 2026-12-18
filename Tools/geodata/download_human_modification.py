#!/usr/bin/env python3
"""Create a provenance manifest for the remote global GHM v3 2022 COG."""

from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from pathlib import Path

RECORD_ID = 14502573
API_URL = f"https://zenodo.org/api/records/{RECORD_ID}"
FILE_NAME = "HMv20240801_2022s_AA_300.tif"
SOURCE_DOI = "10.5281/zenodo.14502573"
PAPER_DOI = "10.1038/s41597-025-04892-2"
ATTRIBUTION = (
    "Theobald, D.M., Oakleaf, J.R., Moncrieff, G., Voigt, M., Kiesecker, J., "
    "and Kennedy, C.M. (2025). Global extent and change in human modification "
    "of terrestrial ecosystems from 1990 to 2022. Scientific Data, 12, 489. "
    "https://doi.org/10.1038/s41597-025-04892-2"
)


def select_file(record: dict[str, object]) -> dict[str, object]:
    files = record.get("files", [])
    if not isinstance(files, list):
        raise RuntimeError("Zenodo record has no file list")
    matches = [
        item for item in files
        if isinstance(item, dict) and item.get("key") == FILE_NAME
    ]
    if len(matches) != 1:
        raise RuntimeError(
            f"Expected exactly one {FILE_NAME}; found {len(matches)}"
        )
    selected = matches[0]
    links = selected.get("links")
    if not isinstance(links, dict):
        raise RuntimeError("Zenodo file record has no links")
    content_url = links.get("content") or links.get("download")
    if not isinstance(content_url, str) or not content_url.startswith("https://"):
        content_url = (
            f"https://zenodo.org/records/{RECORD_ID}/files/"
            f"{FILE_NAME}?download=1"
        )
    size = selected.get("size")
    checksum = selected.get("checksum")
    if not isinstance(size, int) or size <= 0:
        raise RuntimeError("Zenodo file size is invalid")
    if not isinstance(checksum, str) or not checksum.startswith("md5:"):
        raise RuntimeError("Zenodo file MD5 checksum is missing")
    return {
        "name": FILE_NAME,
        "url": content_url,
        "size": size,
        "md5": checksum.split(":", 1)[1],
    }


def build(output: Path) -> Path:
    request = urllib.request.Request(
        API_URL,
        headers={"User-Agent": "REGNARIS-geodata/1.0"},
    )
    with urllib.request.urlopen(request, timeout=90) as response:
        record = json.loads(response.read().decode("utf-8"))

    file_info = select_file(record)
    output.mkdir(parents=True, exist_ok=True)
    manifest = {
        "schemaVersion": 1,
        "datasetId": "global-human-modification-v3-2022-aa-300m",
        "sourceDataset": "Global human modification datasets of terrestrial ecosystems for 2022",
        "sourceYear": 2022,
        "sourceDoi": SOURCE_DOI,
        "sourcePaperDoi": PAPER_DOI,
        "sourceUrl": f"https://zenodo.org/records/{RECORD_ID}",
        "sourceLicense": "Creative Commons Attribution 4.0 International",
        "sourceLicenseUrl": "https://creativecommons.org/licenses/by/4.0/",
        "sourceAttribution": ATTRIBUTION,
        "resolutionMetres": 300,
        "valueRange": [0.0, 1.0],
        "naturalnessRule": "Only score 0.0 is accepted as no detected human modification; NoData remains unknown.",
        "remoteOnly": True,
        "tiles": [file_info],
    }
    destination = output / "ghm-source-manifest.json"
    temporary = output / "ghm-source-manifest.json.tmp"
    temporary.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    temporary.replace(destination)
    print(f"Created remote GHM v3 source manifest: {destination}")
    return destination


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    return parser.parse_args()


def main() -> int:
    try:
        manifest = build(Path(parse_args().output))
    except Exception as exc:
        print(f"GHM source manifest failed: {exc}", file=sys.stderr)
        return 1
    print(f"GHM source manifest ready: {manifest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
