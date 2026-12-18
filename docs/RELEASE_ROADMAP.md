# REGNARIS release roadmap and engineering audit

This file is the current release checklist. A green Python validation job is not an Android build and is not proof that Unity shaders or C# scripts compile.

## Current verified state

- Unity project targets Unity 6000.7.0f1 and URP 17.7.0.
- The runtime has a hybrid orthographic-to-perspective camera.
- Terrain tiles use the RGHT format with DEFLATE payloads, CRC32 validation, and SHA-256 manifest checks.
- The terrain streamer reads local tile files asynchronously and schedules Burst mesh builds.
- The geodata pipeline can download public Copernicus tiles for a bounded area and convert multiple GeoTIFF sources to RGHT tiles.
- The geodata integration test creates two adjacent synthetic GeoTIFFs, generates a tile pyramid, checks RGHT integrity, validates the manifest, and checks a shared tile edge.
- Python CI has passed 31 tests.
- The synthetic preview is disabled by default. It must not cover real streamed terrain.

## Important gaps

- `Data/Manifests/world-terrain.json` is a bootstrap manifest. It contains no production terrain tiles.
- The public Copernicus GLO-90 and GLO-30 data have not been downloaded into this repository.
- The current streamer reads a local `WorldData` folder. A packaged or downloadable data delivery path still needs implementation.
- Unity EditMode tests have not been confirmed in CI.
- No Android APK has been confirmed as built.
- The terrain shader has not yet been compiled by the Unity Editor.
- Device profiling on the target Android phone has not been done.

## Required order of work

1. **Acquire and validate source data.** Download GLO-90 for broad global coverage and GLO-30 Public for higher detail where it is available. Keep the product version, vertical datum, attribution, and licence notices with the source files.
2. **Build the multi-resolution world dataset.** Create a compact global overview. Add finer regional tiles as optional downloads. Do not put a full 30 m global raster into the APK.
3. **Deliver data to the app.** Add a reliable StreamingAssets or remote-download path. Copy data to the persistent cache when required. Verify every tile before it enters the runtime.
4. **Finish terrain streaming.** Validate tile coverage, edge continuity, LOD handover, NoData, memory limits, cancellation, and cache eviction during long camera movement.
5. **Finish the scene and rendering.** Compile the URP shaders in Unity. Confirm the water, lighting, shadows, terrain colours, and perspective transition in a real render.
6. **Run Unity tests and Android build.** Run EditMode tests first. Build an ARM64 Android APK only after tests pass.
7. **Profile and release.** Test on the target phone. Measure startup time, frame rate, memory, storage, heat, touch controls, and long-session stability. Fix measured problems before calling the build final.

## Engineering rules

- Do not replace missing real elevation with a procedural preview in a release build.
- Do not claim that a build succeeded unless the workflow has produced the APK artifact.
- Do not claim that Unity code or shaders pass until a Unity Editor job has compiled and tested them.
- Keep source rasters and temporary mosaics out of the APK.
- Keep the data package and runtime cache within the agreed mobile storage budget.
- Preserve the exact Copernicus attribution and legal notice in the distributed game.
