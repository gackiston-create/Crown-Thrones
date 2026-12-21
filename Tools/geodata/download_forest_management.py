#!/usr/bin/env python3
"""Download the global 100 m natural forest-management classification."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
import urllib.error
import urllib.parse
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


def select_record_file(record: dict[str, object]) -> dict[str, object]:
    files = record.get("files", [])
    if isinstance(files, dict):
        files = list(files.values())
    if not isinstance(files, list):
        raise RuntimeError("Zenodo record has an unsupported files structure")

    candidates: list[dict[str, object]] = []
    available_names: list[str] = []
    for item in files:
        if not isinstance(item, dict):
            continue
        key = str(item.get("key") or item.get("filename") or item.get("name") or "")
        if key:
            available_names.append(key)
        if Path(key).name.lower() == FILE_NAME.lower():
            return item
        if (
            re.search(r"global[_-]forest[_-]management", key, re.IGNORECASE)
            and "100m" in key.lower()
            and key.lower().endswith((".tif", ".tiff"))
        ):
            candidates.append(item)

    if len(candidates) == 1:
        return candidates[0]
    raise RuntimeError(
        f"Could not identify one 100 m forest-management GeoTIFF in Zenodo record "
        f"{RECORD_ID}. Candidates={len(candidates)}. Available files={available_names}"
    )


def get_record_file() -> dict[str, object]:
    """Read Zenodo metadata with bounded retries for transient gateway failures."""
    last_error: Exception | None = None
    record: dict[str, object] | None = None

    for attempt in range(1, 6):
        request = urllib.request.Request(
            API_URL,
            headers={"User-Agent": "REGNARIS-geodata/1.0", "Accept": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                record = json.loads(response.read().decode("utf-8"))
            break
        except urllib.error.HTTPError as exc:
            last_error = exc
            if exc.code not in (408, 425, 429, 500, 502, 503, 504):
                raise
            print(
                f"Zenodo metadata HTTP {exc.code}; retry {attempt}/5.",
                file=sys.stderr,
                flush=True,
            )
        except (urllib.error.URLError, TimeoutError, ConnectionError, json.JSONDecodeError) as exc:
            last_error = exc
            print(
                f"Zenodo metadata request failed; retry {attempt}/5: {exc}",
                file=sys.stderr,
                flush=True,
            )

        if attempt < 5:
            delay = min(40, 5 * (2 ** (attempt - 1)))
            print(f"Retrying Zenodo metadata in {delay}s.", flush=True)
            time.sleep(delay)

    if record is None:
        raise RuntimeError(
            f"Could not read Zenodo record metadata after 5 attempts: {last_error}"
        ) from last_error

    return select_record_file(record)


def get_download_url(file_info: dict[str, object]) -> str:
    links = file_info.get("links", {})
    if isinstance(links, dict):
        for key in ("content", "download"):
            value = links.get(key)
            if isinstance(value, str) and value.startswith("https://"):
                return value
    file_key = str(file_info.get("key") or file_info.get("filename") or FILE_NAME)
    return (
        f"https://zenodo.org/api/records/{RECORD_ID}/files/"
        f"{urllib.parse.quote(file_key, safe='')}/content"
    )


def download_file(
    url: str,
    destination: Path,
    expected_size: int,
    expected_md5: str,
) -> tuple[str, str]:
    """Download with HTTP Range resume and verify the publisher's MD5."""
    temporary = destination.with_suffix(destination.suffix + ".part")
    last_error: Exception | None = None
    host = urllib.parse.urlparse(url).netloc
    print(
        f"Starting forest-management transfer: {expected_size:,} bytes from {host}",
        flush=True,
    )

    for attempt in range(1, 9):
        offset = temporary.stat().st_size if temporary.is_file() else 0
        if offset > expected_size:
            temporary.unlink(missing_ok=True)
            offset = 0
        if offset == expected_size:
            sha256, md5 = hash_file(temporary)
            if md5.lower() == expected_md5.lower():
                temporary.replace(destination)
                return sha256, md5
            temporary.unlink(missing_ok=True)
            offset = 0

        headers = {"User-Agent": "REGNARIS-geodata/1.0"}
        if offset:
            headers["Range"] = f"bytes={offset}-"
        request = urllib.request.Request(url, headers=headers)

        try:
            with urllib.request.urlopen(request, timeout=300) as response:
                status = getattr(response, "status", None)
                if status is None:
                    status = response.getcode()

                print(
                    f"Forest source HTTP {status}; offset={offset:,}; "
                    f"content-length={response.headers.get('Content-Length', 'unknown')}; "
                    f"accept-ranges={response.headers.get('Accept-Ranges', 'unknown')}",
                    flush=True,
                )
                if status not in (200, 206):
                    raise IOError(f"Zenodo returned HTTP {status}")

                append = offset > 0 and status == 206
                if append:
                    content_range = response.headers.get("Content-Range", "")
                    match = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", content_range)
                    if match is None or int(match.group(1)) != offset:
                        raise IOError(
                            "Zenodo returned an invalid Content-Range for the resumed download"
                        )
                    if int(match.group(3)) != expected_size:
                        raise IOError(
                            "Zenodo Content-Range total does not match the published file size"
                        )
                elif offset and status == 200:
                    # The server ignored Range. Restart cleanly rather than append
                    # a second copy of the file to the partial download.
                    temporary.unlink(missing_ok=True)
                    offset = 0

                mode = "ab" if append else "wb"
                received = offset
                with temporary.open(mode) as stream:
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
                    stream.flush()

            if received > expected_size:
                temporary.unlink(missing_ok=True)
                raise IOError(
                    f"forest-management download exceeded expected size: "
                    f"{received} of {expected_size} bytes"
                )

            if received == expected_size:
                sha256, md5 = hash_file(temporary)
                if md5.lower() != expected_md5.lower():
                    temporary.unlink(missing_ok=True)
                    raise IOError(
                        "forest-management source MD5 does not match the Zenodo record"
                    )
                temporary.replace(destination)
                return sha256, md5

            last_error = IOError(
                f"short forest-management download: {received} of {expected_size} bytes"
            )
            print(
                f"Download stopped at {received:,}/{expected_size:,} bytes; "
                f"resuming (attempt {attempt}/8).",
                flush=True,
            )
        except Exception as exc:
            last_error = exc
            print(
                f"Forest-management download attempt {attempt}/8 failed: {exc}",
                file=sys.stderr,
                flush=True,
            )

        if attempt < 8:
            time.sleep(min(30, attempt * 3))

    raise RuntimeError(
        f"Could not complete the forest-management download: {last_error}"
    ) from last_error


def build(args: argparse.Namespace) -> Path:
    output = Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    metadata = get_record_file()
    expected_size = int(metadata["size"])
    expected_md5 = str(metadata["checksum"]).removeprefix("md5:")
    download_url = get_download_url(metadata)
    print(
        f"Selected Zenodo source file: {metadata.get('key') or metadata.get('filename')}; "
        f"size={expected_size:,} bytes",
        flush=True,
    )
    source_file_name = Path(str(metadata.get("key") or metadata.get("filename") or FILE_NAME)).name
    raster_path = output / source_file_name

    if raster_path.is_file() and raster_path.stat().st_size == expected_size:
        sha256, md5 = hash_file(raster_path)
        if md5.lower() != expected_md5.lower():
            raster_path.unlink()
            sha256, md5 = download_file(
                download_url, raster_path, expected_size, expected_md5
            )
    else:
        raster_path.unlink(missing_ok=True)
        sha256, md5 = download_file(
            download_url, raster_path, expected_size, expected_md5
        )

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
            "path": source_file_name,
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
