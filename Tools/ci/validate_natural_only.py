#!/usr/bin/env python3
"""Reject human-made map objects from REGNARIS scenes and runtime assets."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ASSET_ROOT = ROOT / "Assets"

FORBIDDEN_NAME = re.compile(
    r"(?<![a-z])(?:"
    r"cities|city|towns?|villages?|settlements?|hamlets?|buildings?|houses?|"
    r"roads?|highways?|streets?|railways?|railroads?|bridges?|ports?|harbou?rs?|"
    r"airports?|runways?|farms?|plantations?|croplands?|crop[ _-]?fields?|farm[ _-]?fields?|factory|factories|"
    r"industrials?|mines?|quarries?|dams?|canals?|reservoirs?|"
    r"power[ _-]?lines?|power[ _-]?plants?|irrigation|pipelines?|substations?|"
    r"orchards?|pastures?|ranches?|grazing|agricultur(?:e|al)|mining|quarrying|logging|clearcuts?|forestry|"\n    r"wind[ _-]?farms?|solar[ _-]?farms?|tree[ _-]?crops?|agroforestry|"
    r"parking|stadiums?|landfills?|wind[ _-]?turbines?|fences?|walls?|drainage|ditches?|"\n    r"golf[ _-]?courses?|military[ _-]?bases?|artificial|anthropogenic|urban|suburban|"
    r"construction|infrastructure|"
    r"political[ _-]?borders?|administrative[ _-]?(?:borders?|boundaries)|"
    r"country[ _-]?labels?"
    r")(?![a-z])",
    re.IGNORECASE,
)

CSHARP_OBJECT_NAME = re.compile(
    r'new\s+GameObject\s*\(\s*"([^"]+)"\s*\)|'
    r'\.name\s*=\s*"([^"]+)"'
)
UNITY_NAME = re.compile(r"^\s*m_Name:\s*(.*?)\s*$")


def candidate_names(path: Path, source: str) -> list[str]:
    names: list[str] = []
    if path.suffix.lower() in {".cs", ".js", ".boo"}:
        for match in CSHARP_OBJECT_NAME.finditer(source):
            names.append(match.group(1) or match.group(2))
    elif path.suffix.lower() in {".unity", ".prefab", ".asset"}:
        names.extend(
            match.group(1)
            for line in source.splitlines()
            if (match := UNITY_NAME.match(line))
        )
    return names


def find_forbidden_names(root: Path = ASSET_ROOT) -> list[str]:
    if not root.exists():
        return [f"REGNARIS asset directory is missing: {root}"]

    violations: list[str] = []
    supported = {".cs", ".js", ".boo", ".unity", ".prefab", ".asset"}
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue

        relative_parts = path.relative_to(root).parts
        path_names = list(relative_parts[:-1]) + [path.stem]
        for name in path_names:
            if FORBIDDEN_NAME.search(name):
                violations.append(
                    f"human-made map asset path '{name}' in {path.relative_to(root)}"
                )
                break

        if path.suffix.lower() not in supported:
            continue
        try:
            source = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            violations.append(f"asset is not UTF-8 text: {path.relative_to(ROOT)}")
            continue

        for name in candidate_names(path, source):
            if FORBIDDEN_NAME.search(name):
                try:
                    display_path = path.relative_to(ROOT)
                except ValueError:
                    display_path = path
                violations.append(
                    f"human-made map object name '{name}' in {display_path}"
                )
    return violations


def main() -> int:
    violations = find_forbidden_names()
    if violations:
        print("REGNARIS natural-only validation failed:")
        for violation in violations:
            print(f"- {violation}")
        return 1

    print("REGNARIS natural-only validation passed. No human-made map object names found.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
