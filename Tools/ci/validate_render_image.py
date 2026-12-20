#!/usr/bin/env python3
"""Reject terrain renders that are valid PNGs but visually broken."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
from PIL import Image

MIN_COVERAGE = 0.60
MIN_LUMA_STD = 6.0
MAX_SPECKLE = 0.020
MAX_BANDING = 0.45
MIN_COHERENCE = 0.55
DEFAULT_CLEAR = (14, 19, 27)


def luminance(rgb: np.ndarray) -> np.ndarray:
    return rgb[..., 0] * 0.2126 + rgb[..., 1] * 0.7152 + rgb[..., 2] * 0.0722


def box_blur(image: np.ndarray, radius: int) -> np.ndarray:
    size = radius * 2 + 1
    padded = np.pad(image, radius, mode="edge")
    integral = np.cumsum(np.cumsum(padded, axis=0), axis=1)
    integral = np.pad(integral, ((1, 0), (1, 0)))
    h, w = image.shape
    total = (
        integral[size:size + h, size:size + w]
        - integral[0:h, size:size + w]
        - integral[size:size + h, 0:w]
        + integral[0:h, 0:w]
    )
    return total / float(size * size)


def median3(image: np.ndarray) -> np.ndarray:
    padded = np.pad(image, 1, mode="edge")
    h, w = image.shape
    stack = np.stack([
        padded[dy:dy + h, dx:dx + w]
        for dy in range(3) for dx in range(3)
    ])
    return np.median(stack, axis=0)


def measure(path: Path, clear_color: Tuple[int, int, int] = DEFAULT_CLEAR) -> Dict[str, float]:
    with Image.open(path) as handle:
        rgb = np.asarray(handle.convert("RGB"), dtype=np.float32)
    height, width, _ = rgb.shape
    luma = luminance(rgb)
    clear = np.asarray(clear_color, dtype=np.float32)
    covered = np.abs(rgb - clear).max(axis=2) > 6.0
    coverage = float(covered.mean())
    land = luma[covered] if covered.any() else luma.ravel()
    luma_std = float(land.std())
    outliers = np.abs(luma - median3(luma)) > 14.0
    speckle = float((outliers & covered).sum() / max(1, covered.sum()))
    row_mean = luma.mean(axis=1)
    kernel = np.ones(15) / 15.0
    trend = np.convolve(np.pad(row_mean, 7, mode="edge"), kernel, mode="valid")
    residual = row_mean - trend
    banding = float(residual.std() / max(luma.std(), 1.0))
    blurred = box_blur(luma, 4)
    coherence = float(blurred.std() / max(luma.std(), 1e-6))
    return {
        "width": float(width), "height": float(height), "coverage": coverage,
        "luma_std": luma_std, "speckle": speckle, "banding": banding,
        "coherence": coherence,
    }


def evaluate(metrics: Dict[str, float]) -> List[str]:
    problems = []
    if metrics["coverage"] < MIN_COVERAGE:
        problems.append(f"coverage {metrics['coverage']:.2f} < {MIN_COVERAGE}")
    if metrics["luma_std"] < MIN_LUMA_STD:
        problems.append(f"flat image: luminance std {metrics['luma_std']:.1f} < {MIN_LUMA_STD}")
    if metrics["speckle"] > MAX_SPECKLE:
        problems.append(f"speckle noise {metrics['speckle']:.3f} > {MAX_SPECKLE}")
    if metrics["banding"] > MAX_BANDING:
        problems.append(f"horizontal banding {metrics['banding']:.2f} > {MAX_BANDING}")
    if metrics["coherence"] < MIN_COHERENCE:
        problems.append(f"incoherent detail {metrics['coherence']:.2f} < {MIN_COHERENCE}")
    return problems


def main(argv: List[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("images", nargs="+", type=Path)
    parser.add_argument("--json", type=Path)
    parser.add_argument("--clear-color", default=",".join(map(str, DEFAULT_CLEAR)))
    args = parser.parse_args(argv)
    clear_color = tuple(int(part) for part in args.clear_color.split(","))
    report = {}
    failed = False
    for image in args.images:
        metrics = measure(image, clear_color)
        problems = evaluate(metrics)
        report[image.name] = {"metrics": metrics, "problems": problems}
        status = "FAIL" if problems else "ok"
        print(f"[{status}] {image.name}: " +
              ", ".join(f"{key}={value:.3f}" for key, value in metrics.items()
                        if key not in ("width", "height")))
        for problem in problems:
            print("       - " + problem)
        failed = failed or bool(problems)
    if args.json:
        args.json.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
