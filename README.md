# REGNARIS

REGNARIS is a natural-world exploration and strategy map project. The world contains natural landforms, water, climate, vegetation, and biomes only. It does not show cities, villages, buildings, roads, farms, or other human-made features. Its map foundation uses a flat projected world surface with real elevation, streamed terrain tiles, and a camera that transitions from a global orthographic view to true perspective at close range.

## Technology baseline
- Engine: Unity 6.7 LTS (6000.7.0f1)
- Render pipeline: Universal Render Pipeline 17.7
- Primary language: C#
- CPU acceleration: Burst 1.8.31 and the Unity Job System
- SIMD math: Unity Mathematics core module
- Input: Unity Input System 6.7.0
- GPU work: HLSL and compute shaders, where supported
- Target: Android, ARM64
- Data preparation: Python, with GDAL/rasterio and PROJ as geospatial tools
- Source control: GitHub; automation: GitHub Actions

## Current repository state
This is an active development foundation, not a feature-complete playable game. Production terrain files are generated as GitHub Actions artifacts and are not committed to the repository. A verified global ETOPO terrain artifact exists, but the latest global natural-world overlay and the new GSHHG polygon-derived land-water topology must pass their production artifact gates before Level 1 can be accepted. No APK has been built.

The committed foundation includes geographic coordinate types, Web Mercator XYZ addressing, a height-tile mesh builder, asynchronous Burst vertex generation, a hybrid orthographic-to-perspective camera, touch and Editor mouse controls, a terrain tile streaming controller, a world-scale water surface, a camera input controller, device-based performance tiers, a procedural preview, a raster-to-runtime-tile data preparation tool, an RGHT binary reader, manifest validation, Unity EditMode tests, and CI definitions. The global terrain build has an explicit full-world coverage gate: every XYZ tile at every declared zoom must exist, not merely a valid subset. Level 1 now also has a GSHHG L1-L5 polygon acquisition (including the selected Antarctic ice-front), global land-water mask generation, manifest verification, and Unity tile-streaming integration. The polygon mask is applied to both the terrain shader and the per-tile bathymetric water shader, so below-sea-level land is not automatically rendered as ocean.

## Open the project
1. Install Unity 6000.7.0f1.
2. Install Android Build Support, including SDK, NDK, and OpenJDK.
3. Clone this repository and open its root in Unity Hub.
4. Wait for package resolution and script compilation.
5. Run REGNARIS > Setup > Configure URP for Mobile.
6. Run REGNARIS > Setup > Generate Startup Scene.
7. Open Assets/Regnaris/Scenes/REGNARIS_Startup.unity and enter Play Mode.

The generated terrain is only a procedural preview. It is not real global elevation data.

## Layout
- Assets/Regnaris/Editor: editor setup and build automation
- Assets/Regnaris/Runtime: gameplay and map runtime code
- Data: data manifests and schemas
- Tools: CI and geospatial tooling
- docs: architecture and development notes

## World-coordinate rules
- Source coordinates use longitude/latitude degrees.
- Source elevation data must declare its CRS and vertical datum.
- Runtime tile addressing uses Web Mercator XYZ.
- Projected coordinates remain double precision during geospatial calculations.
- Unity scene positions must remain local to a moving origin.
- Terrain meshes must use consistent shared edge samples.
- Elevation rasters are stored north-to-south. Runtime meshes must reverse rows to use south-to-north Unity Z coordinates.
- The global map is flat. Elevation provides the 3D terrain. Close zoom uses true perspective.

## Data preparation
Install Python dependencies with:
python -m pip install -r Tools/geodata/requirements.txt

Use Tools/geodata/generate_tiles.py to reproject a source DEM into compressed float32 RGHT tiles. The runtime binary includes dimensions, height range, NoData marker, CRC32, and raw DEFLATE compression. The manifest includes SHA-256 checksums. Start with low zoom levels and a small source raster. Inspect vertical units, NoData coverage, and shared tile edges before processing a global dataset. See Tools/geodata/README.md.

## Data policy
Do not commit generated Unity folders. Large source rasters and binary assets use Git LFS. Keep source datasets, processed runtime tiles, and build output separate. Do not add tokens, Unity credentials, signing keys, or keystores to this repository.

## CI
The runtime reads RGHT tiles from Application.persistentDataPath/WorldData. Runtime tile resolution is limited to 513 samples per side.

The GitHub Actions workflow validates the project on pushes and pull requests. A push commit containing `[natural]` builds the global natural-world layers. A commit containing `[data]` builds both the terrain and natural-world datasets. A commit containing `[build]` runs both data pipelines, Unity EditMode tests, and the Android APK build when the Unity license is available. The workflow can also be started manually from the Actions tab.

For the Android APK build, add the GitHub Actions secrets `UNITY_EMAIL` and `UNITY_PASSWORD`. GameCI CLI v0.1.83 supports Unity Personal account activation with those two credentials, so `UNITY_LICENSE` is not required for the APK path. The optional `UNITY_LICENSE` secret (contents of a legacy `.ulf` file) enables the separate EditMode test job. Do not put any of these values in source files or commit them.

A commit message containing `[license-check]` runs a non-build check for the three Unity Personal secrets. It does not run Unity tests or build an APK.

Generated data and APK artifacts are retained for 30 days. A green Python validation job does not mean that Unity compiled the project or that an APK exists.

## Status
Active development. This is the initial project foundation, not a feature-complete map or APK.

## Data attribution

The app package includes `Assets/StreamingAssets/CREDITS.txt`. It lists the data sources, licenses, required attribution, and the changes made for REGNARIS. The generated natural-world manifest also preserves source manifests and checksums.
