#!/usr/bin/env python3
"""Fast structural checks for the REGNARIS Unity repository."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

REQUIRED_FILES = (
    "README.md",
    "Assets/StreamingAssets/CREDITS.txt",
    "Packages/manifest.json",
    "ProjectSettings/ProjectVersion.txt",
    "Assets/Regnaris/Runtime/Geography/GeoCoordinate.cs",
    "Assets/Regnaris/Runtime/Geography/WebMercatorProjection.cs",
    "Assets/Regnaris/Runtime/Streaming/TileKey.cs",
    "Assets/Regnaris/Runtime/Terrain/HeightTileMeshBuilder.cs",
    "Assets/Regnaris/Runtime/Camera/HybridProjectionCamera.cs",
    "Assets/Regnaris/Runtime/Terrain/NaturalLandCoverTileLoader.cs",
    "Assets/Regnaris/Runtime/Terrain/LandWaterTileLoader.cs",
    "Assets/Regnaris/Runtime/Terrain/LandWaterTileLoader.cs.meta",
    "Assets/Regnaris/Runtime/Terrain/NaturalLandCoverTileLoader.cs.meta",
    "Assets/Regnaris/Runtime/Rendering/WorldTerrain.shader",
    "Assets/Regnaris/Runtime/Rendering/WorldWaterBathymetric.shader",
    "Tools/geodata/generate_natural_tiles.py",
    "Tools/geodata/download_worldcover_tiles.py",
    "Tools/geodata/download_hydrorivers.py",
    "Tools/geodata/download_hydrorivers_gdb.py",
    "Tools/geodata/download_forest_management.py",
    "Tools/geodata/download_glwd.py",
    "Tools/geodata/download_human_modification.py",
    "Tools/geodata/download_koppen_geiger.py",
    "Tools/geodata/validate_natural_manifest.py",
    "docs/NATURAL_LANDCOVER_SPEC.md",
    "Assets/Regnaris/Editor/CiBuild.cs",
    "Tools/geodata/validate_manifest.py",
    "Tools/geodata/download_gshhg.py",
    "Tools/geodata/generate_land_water_tiles.py",
    "Tools/geodata/validate_land_water_manifest.py",
    "Tools/geodata/tests/test_land_water_manifest.py",
    "Tools/geodata/tests/test_land_water_generation.py",
)


def validate_natural_runtime(root: Path = ROOT) -> list[str]:
    """Check that the natural mask loader is connected to tile streaming and shader."""
    required_tokens = {
        "Assets/Regnaris/Runtime/Terrain/LandWaterTileLoader.cs": (
            "TileActivated",
            "TileDeactivated",
            "ComputeSha256",
            "SetLandWaterMask",
            "TextureFormat.RGBA32",
            "TrimCache",
        ),
        "Assets/Regnaris/Runtime/Terrain/NaturalLandCoverTileLoader.cs": (
            "TileActivated",
            "TileDeactivated",
            "Texture2D",
            "LoadImage(bytes, false)",
            "ComputeSha256",
            "SetNaturalMask",
            "SetNaturalMask(null)",
            "textureCache",
            "TrimCache",
            "HandleLowMemory",
        ),
        "Assets/Regnaris/Runtime/Streaming/TerrainTileStreamingController.cs": (
            "event Action<TileKey, TerrainTileView> TileActivated",
            "event Action<TileKey> TileDeactivated",
            "TileActivated?.Invoke",
            "TileDeactivated?.Invoke",
            "Shader.SetGlobalVector(",
            "_RegnarisWorldOrigin",
            "prioritizedDesiredTiles.RemoveRange(maxResidentTiles, overflow)",
            "desiredTiles.Remove(prioritizedDesiredTiles[index])",
        ),
        "Assets/Regnaris/Runtime/Terrain/TerrainTileView.cs": (
            "MaterialPropertyBlock",
            "SetNaturalMask",
            "SetLandWaterMask",
            "_LandWaterMaskEnabled",
            "LandWaterMaskId",
            'transform.Find("Bathymetric Water")',
            "_NaturalMaskEnabled",
            "ownedNaturalMask",
        ),
        "Assets/Regnaris/Runtime/Rendering/WorldTerrain.shader": (
            "TEXTURE2D(_NaturalMask)",
            "TEXTURE2D(_LandWaterMask)",
            "_LandWaterMaskEnabled",
            "polygonWaterBlend",
            "SAMPLE_TEXTURE2D(_NaturalMask",
            "_NaturalMaskEnabled",
            "_NaturalMaskStrength",
            "naturalMask.a * _NaturalMaskEnabled * _NaturalMaskStrength",
            "_RegnarisWorldOrigin",
            "stablePositionWS",
        ),
        "Assets/Regnaris/Runtime/Rendering/WorldWaterBathymetric.shader": (
            "TEXTURE2D(_LandWaterMask)",
            "_LandWaterMaskEnabled",
            "polygonLand",
            "clip(0.5 -",
        ),
        "Assets/Regnaris/Runtime/Rendering/WorldWater.shader": (
            "_RegnarisWorldOrigin",
            "stablePosition",
        ),
        "Assets/Regnaris/Runtime/Bootstrap/RegnarisWorldBootstrap.cs": (
            "AddComponent<NaturalLandCoverTileLoader>",
            "AddComponent<LandWaterTileLoader>",
            "landWater.Configure(streaming)",
            "naturalLandCover.Configure(streaming)",
        ),
        "Assets/Regnaris/Runtime/Performance/WorldRuntimeProfile.cs": (
            "ConfigureRuntimeBudget(1, 2, 1, 15)",
            "ConfigureRuntimeBudget(1, 4, 2, 16)",
            "ConfigureRuntimeBudget(1, 6, 3, 24)",
        ),
    }

    errors: list[str] = []
    for relative_path, tokens in required_tokens.items():
        path = root / relative_path
        if not path.is_file():
            errors.append(f"natural runtime contract file missing: {relative_path}")
            continue
        source = path.read_text(encoding="utf-8")
        for token in tokens:
            if token not in source:
                errors.append(
                    f"natural runtime contract token missing in {relative_path}: {token}"
                )
    return errors


def validate_build_shader_references(root: Path = ROOT) -> list[str]:
    """Ensure generated startup scenes retain explicit shader material references."""
    required_tokens = {
        "Assets/Regnaris/Editor/CiBuild.cs": (
            "EnsureMaterialAsset(",
            "WorldTerrain.shader",
            "WorldWater.shader",
            "REGNARIS_WorldTerrain.mat",
            "REGNARIS_WorldWater.mat",
            "WorldWaterBathymetric.shader",
            "REGNARIS_BathymetricWater.mat",
            "BathymetricWaterShaderPath",
            "BathymetricWaterMaterialPath",
            'SetMaterialReference(bootstrap, "terrainMaterialAsset"',
            'SetMaterialReference(streaming, "waterMaterialAsset"',
            'SetMaterialReference(streaming, "bathymetricWaterMaterialAsset"',
            'SetBooleanValue(streaming, "useBathymetricWater", true)',
            'property.boolValue = value',
        ),
        "Assets/Regnaris/Runtime/Bootstrap/RegnarisWorldBootstrap.cs": (
            "[SerializeField] private Material terrainMaterialAsset;",
            "new Material(terrainMaterialAsset)",
        ),
        "Assets/Regnaris/Runtime/Streaming/TerrainTileStreamingController.cs": (
            "[SerializeField] private Material waterMaterialAsset;",
            "[SerializeField] private Material bathymetricWaterMaterialAsset;",
            "Resources.Load<Material>(\"REGNARIS_BathymetricWater\")",
            "new Material(sourceMaterial)",
        ),
    }

    errors: list[str] = []
    for relative_path, tokens in required_tokens.items():
        path = root / relative_path
        if not path.is_file():
            errors.append(f"build shader reference file missing: {relative_path}")
            continue
        source = path.read_text(encoding="utf-8")
        for token in tokens:
            if token not in source:
                errors.append(
                    f"build shader reference token missing in {relative_path}: {token}"
                )
    return errors


def validate_unity_build_automation_hook(root: Path = ROOT) -> list[str]:
    """Check that the UBA Android target can call the deterministic pre-export hook."""
    relative_path = "Assets/Regnaris/Editor/CiBuild.cs"
    path = root / relative_path
    if not path.is_file():
        return [f"Unity Build Automation hook file missing: {relative_path}"]

    source = path.read_text(encoding="utf-8")
    required_tokens = (
        "PrepareForUnityBuildAutomation()",
        "EnsureStartupScene(false)",
        "RegnarisProjectSetup.ConfigureUrpForMobile()",
        "EditorUserBuildSettings.buildAppBundle = false",
        "PlayerSettings.Android.targetArchitectures = AndroidArchitecture.ARM64",
    )
    return [
        f"Unity Build Automation hook token missing in {relative_path}: {token}"
        for token in required_tokens
        if token not in source
    ]


def validate_workflow_runner_stability(root: Path = ROOT) -> list[str]:
    """Pin CI away from the affected ubuntu-latest/26.04 runner image."""
    workflow_path = root / ".github/workflows/ci.yml"
    if not workflow_path.is_file():
        return ["workflow file missing for runner stability validation"]

    workflow_text = workflow_path.read_text(encoding="utf-8")
    runner_count = workflow_text.count("runs-on:")
    pinned_count = workflow_text.count("runs-on: ubuntu-24.04")
    errors: list[str] = []

    if pinned_count != runner_count or runner_count == 0:
        errors.append(
            "all GitHub Actions jobs must use the pinned ubuntu-24.04 runner"
        )

    for job_name in ("world-terrain-data", "natural-river-data", "polygon-land-water-data"):
        marker = f"  {job_name}:"
        start = workflow_text.find(marker)
        if start < 0:
            errors.append(f"workflow job missing: {job_name}")
            continue

        next_job = workflow_text.find("\n  ", start + len(marker))
        block = workflow_text[start:] if next_job < 0 else workflow_text[start:start + next_job]
        if "timeout-minutes: 360" not in block:
            errors.append(
                f"{job_name} must declare a 360-minute timeout"
            )

    return errors



def validate_natural_source_warp_strategy(root: Path = ROOT) -> list[str]:
    """Guard the remote COG spatial-subset strategy and useful zoom threshold."""
    generator_path = root / "Tools/geodata/generate_natural_tiles.py"
    workflow_path = root / ".github/workflows/ci.yml"
    errors: list[str] = []
    if not generator_path.is_file():
        errors.append("natural tile generator is missing")
        return errors

    generator = generator_path.read_text(encoding="utf-8")
    for token in (
        "@lru_cache(maxsize=2)",
        "def subset_mosaic_vrt(",
        "worldcover-subsets",
        "GDAL_HTTP_MAX_RETRY=5",
        "label=f\"WorldCover (",
        "--worldcover-min-zoom\", type=int, default=4",
    ):
        if token not in generator:
            errors.append(f"natural source warp strategy is missing: {token}")

    if not workflow_path.is_file():
        errors.append("workflow file is missing for natural source warp validation")
    elif "--worldcover-min-zoom 4" not in workflow_path.read_text(encoding="utf-8"):
        errors.append("natural data workflow must use --worldcover-min-zoom 4")
    return errors


def validate_android_test_gate(root: Path = ROOT) -> list[str]:
    """Ensure APK builds wait for EditMode tests when they actually run."""
    workflow_path = root / ".github/workflows/ci.yml"
    if not workflow_path.is_file():
        return ["workflow file missing for Android test-gate validation"]

    workflow = workflow_path.read_text(encoding="utf-8")
    required = (
        "needs: [license-check, world-terrain-data, natural-river-data, polygon-land-water-data, unity-editmode]",
        "always()",
        "needs.unity-editmode.result == 'success' || needs.unity-editmode.result == 'skipped'",
        "needs.natural-river-data.result == 'success'",
        "needs.polygon-land-water-data.result == 'success'",
    )
    return [
        f"Android build gate is missing: {token}"
        for token in required
        if token not in workflow
    ]


def main() -> int:
    errors: list[str] = []

    for relative_path in REQUIRED_FILES:
        if not (ROOT / relative_path).is_file():
            errors.append(f"required file missing: {relative_path}")

    version_path = ROOT / "ProjectSettings/ProjectVersion.txt"
    if version_path.is_file():
        version_text = version_path.read_text(encoding="utf-8")
        if "m_EditorVersion: 6000.7.0f1" not in version_text:
            errors.append("Unity Editor version is not pinned to 6000.7.0f1")

    package_path = ROOT / "Packages/manifest.json"
    if package_path.is_file():
        try:
            manifest = json.loads(package_path.read_text(encoding="utf-8"))
            urp = manifest.get("dependencies", {}).get(
                "com.unity.render-pipelines.universal"
            )
            expected_packages = {
                "com.unity.burst": "1.8.31",
                "com.unity.inputsystem": "6.7.0",
                "com.unity.render-pipelines.universal": "17.7.0",
                "com.unity.test-framework": "1.4.6",
            }
            for package_name, expected_version in expected_packages.items():
                actual_version = manifest.get("dependencies", {}).get(package_name)
                if actual_version != expected_version:
                    errors.append(
                        f"{package_name} must be pinned to {expected_version}; "
                        f"found {actual_version!r}"
                    )
        except json.JSONDecodeError as exc:
            errors.append(f"Packages/manifest.json is invalid JSON: {exc}")

    workflow_path = ROOT / ".github/workflows/ci.yml"
    if workflow_path.is_file():
        workflow_text = workflow_path.read_text(encoding="utf-8")
        required_pipeline_tokens = (
            "Create remote Köppen-Geiger climate source manifest",
            "--climate BuildData/Climate/koppen-geiger-source-manifest.json",
            "--human-modification BuildData/HumanModification/ghm-source-manifest.json",
            "--glwd BuildData/GLWD/glwd-source-manifest.json",
        )
        for token in required_pipeline_tokens:
            if token not in workflow_text:
                errors.append(f"natural data workflow is missing: {token}")

    data_manifest = ROOT / "Data/Manifests/world-terrain.json"
    if data_manifest.is_file():
        try:
            json.loads(data_manifest.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"world terrain manifest is invalid JSON: {exc}")

    runtime_root = ROOT / "Assets/Regnaris"
    if runtime_root.exists():
        for script_path in runtime_root.rglob("*.cs"):
            source = script_path.read_text(encoding="utf-8")
            relative = script_path.relative_to(ROOT)
            if "\r" in source:
                errors.append(f"CRLF line endings found: {relative}")
            if "<<<<<<< " in source or ">>>>>>> " in source:
                errors.append(f"merge conflict marker found: {relative}")

    setup_path = ROOT / "Assets/Regnaris/Editor/RegnarisProjectSetup.cs"
    if setup_path.is_file():
        setup_source = setup_path.read_text(encoding="utf-8")
        if 'PlayerSettings.SetPropertyInt(' not in setup_source:
            errors.append(
                "cloud project setup must configure Input System through PlayerSettings API"
            )

    errors.extend(validate_natural_runtime(ROOT))
    errors.extend(validate_build_shader_references(ROOT))
    errors.extend(validate_unity_build_automation_hook(ROOT))
    errors.extend(validate_workflow_runner_stability(ROOT))
    errors.extend(validate_natural_source_warp_strategy(ROOT))
    errors.extend(validate_android_test_gate(ROOT))

    if errors:
        print("REGNARIS repository validation failed:")
        for error in errors:
            print(f"- {error}")
        return 1

    script_count = len(list(runtime_root.rglob("*.cs")))
    print(
        "REGNARIS repository validation passed "
        f"(Unity 6000.7.0f1, URP 17.7.0, {script_count} C# files)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
