#!/usr/bin/env python3
"""Create provenance metadata for the remote 1991-2020 Köppen-Geiger COG."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

SOURCE_URL = (
    "https://data.naturalcapitalalliance.stanford.edu/download/global/"
    "koppen_geiger_climatezones/koppen_geiger_climatezones_1991_2020_1km.tif"
)
ATTRIBUTION = (
    "Beck, H.E., McVicar, T.R., Vergopolan, N., Berg, A., Lutsko, N.J., "
    "Dufour, A., Zeng, Z., Jiang, X., van Dijk, A.I.J.M., and Miralles, D.G. "
    "(2023). High-resolution (1 km) Köppen-Geiger maps for 1901-2099 based on "
    "constrained CMIP6 projections. Scientific Data, 10, 724. "
    "https://doi.org/10.1038/s41597-023-02549-6"
)


def build(output: Path) -> Path:
    output.mkdir(parents=True, exist_ok=True)
    manifest = {
        "schemaVersion": 1,
        "datasetId": "koppen-geiger-1991-2020-1km",
        "sourceDataset": "Köppen-Geiger climate classification 1991-2020 at 1 km",
        "sourceYear": 2020,
        "sourcePeriod": "1991-2020",
        "sourceDoi": "10.1038/s41597-023-02549-6",
        "sourceUrl": "https://www.gloh2o.org/koppen/",
        "sourceLicense": "Creative Commons Attribution 4.0 International",
        "sourceLicenseUrl": "https://creativecommons.org/licenses/by/4.0/",
        "sourceAttribution": ATTRIBUTION,
        "resolutionMetres": 1000,
        "coordinateReferenceSystem": "EPSG:4326",
        "classification": "Köppen-Geiger 30-class scheme",
        "remoteOnly": True,
        "tiles": [{
            "path": "koppen_geiger_climatezones_1991_2020_1km.tif",
            "url": SOURCE_URL,
        }],
    }
    destination = output / "koppen-geiger-source-manifest.json"
    temporary = output / "koppen-geiger-source-manifest.json.tmp"
    temporary.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    temporary.replace(destination)
    print(f"Köppen-Geiger source manifest ready: {destination}")
    return destination


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    return parser.parse_args()


if __name__ == "__main__":
    build(Path(parse_args().output))
