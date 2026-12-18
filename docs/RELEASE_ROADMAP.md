# REGNARIS release roadmap and engineering audit

This file is the current release checklist. A green Python validation job is not an Android build and is not proof that Unity shaders or C# scripts compile.

## Current verified state

- Unity project targets Unity 6000.7.0f1 and URP 17.7.0.
- The runtime has a hybrid orthographic-to-perspective camera.
- Terrain tiles use the RGHT format with DEFLATE payloads, CRC32 validation, and SHA-256 manifest checks.
- The terrain streamer reads local tile files asynchronously and schedules Burst mesh builds.
- The geodata pipeline can download the global NOAA ETOPO 2022 source, download optional public Copernicus tiles for bounded areas, and convert multiple GeoTIFF sources to RGHT tiles.
- The Unity runtime can load the manifest and tiles from Android StreamingAssets when no persistent copy exists.
- The geodata integration test creates two adjacent synthetic GeoTIFFs, generates a tile pyramid, checks RGHT integrity, validates the manifest, and checks a shared tile edge.
- The latest global ETOPO build (run `50321878228`) produced 5,461 RGHT tiles. Its verified artifact is 1,200,288,029 bytes (about 1.20 GB) and passed the 1.5 GB budget. The artifact expires on 2026-12-25.
- GitHub Actions jobs now use the pinned `ubuntu-24.04` image. The two geodata build jobs declare the full 360-minute job timeout. This avoids the recent Ubuntu 26.04 runner shutdown reports during long processing.
- The ESA WorldCover source index selects public 3-by-3-degree COG tiles by bounding box. The full source collection is about 117 GB; the pipeline uses remote HTTP range reads and does not download the full collection.
- The natural land-cover generator creates aligned RGBA PNG XYZ tiles with nearest-neighbour categorical resampling, strict NoData transparency, source attribution, copied source manifests, class counts, and SHA-256 checksums. A separate validator checks policy, paths, PNG dimensions, palette, source-manifest hashes, and tile hashes.
- The WorldCover downloader selects public 3-degree COG tiles by geographic bounding box, verifies content length, and records SHA-256 provenance. The HydroRIVERS downloader verifies the global ZIP, safely extracts the Shapefile bundle, and records hashes.
- The natural land-cover generator builds lazy VRT mosaics so it does not open thousands of source rasters at once. It reads ESA WorldCover COGs through remote HTTP range requests, uses the experimental 100 m forest-management map to accept only unmanaged class 11 where GHM v3 reports an all-threats score of exactly 0.0, adds GLWD v2 natural water and wetland classes, and rasterizes HydroRIVERS lines in bounded batches from zoom 4 and filters small stream orders by map scale. GLWD suppresses river lines over reservoirs and other excluded water classes.
- The natural runtime contract is checked by CI: tile activation/deactivation events, texture ownership, shader sampling, and bootstrap wiring must all be present.
- Natural textures use a bounded 48-entry LRU cache. Low-memory events reduce the inactive cache target to 8. Android terrain resident-tile limits are now 15/16/24 for low/balanced/high tiers. The low tier was raised to 15 because the landscape viewport can require a 5-by-3 tile set at close zoom.
- The forest-management downloader verifies the Zenodo source against its published MD5 and records SHA-256 provenance. The source archive is available in the CI cache. The natural build can acquire GLWD v2, HydroRIVERS, the remote GHM v3 source manifest, and the 1991-2020 Köppen-Geiger climate source manifest. Run 468 acquired all source inputs but its generator step was cancelled after the Ubuntu 26.04 runner received a shutdown signal. No natural-world artifact was uploaded. The latest workflow now pins all jobs to Ubuntu 24.04 and gives both data-generation jobs an explicit 360-minute timeout. A clean run on the pinned image is required.
- Unity now has an optional natural land-cover tile loader. The terrain streamer exposes tile lifecycle events, each tile can own a mask texture, and the terrain shader blends the natural layer through per-renderer property blocks. This code has passed repository structure checks only; it has not been compiled by Unity.
- The latest verified GitHub Actions artifact is `REGNARIS-world-terrain-data` from run `50321878228`. It contains 5,461 tiles and 1,200,288,029 bytes. The current artifact expires on 2026-12-25; new artifacts now use a 30-day retention period.
- Latest verified Python CI (run `50338571578`, workflow run 473) passed 102 geodata tests and 8 project/runtime policy tests. It also passed the terrain manifest, Unity project structure, and natural-only asset checks on Ubuntu 24.04. A second validation run (474) passed after the runner-stability check was added.
- The natural-only asset validator scans Unity assets for human-made scene-object names.
- The RGHT generator rejects known Copernicus DSM source manifests so surface features are not silently treated as bare-earth terrain.
- The tested WorldCover mapper always excludes cropland and built-up classes. It accepts forest-management class 11 only where GHM v3 reports exactly 0.0, keeps observed snow/ice, and requires independent evidence for shrubland, grassland, mangrove, bare ground, inland water, and wetlands. The global tile generator supports WorldCover, forest-management, GLWD v2, HydroRIVERS, and Köppen-Geiger climate inputs. A tundra class is created only where WorldCover moss/lichen overlaps polar climate classes ET (30) or EF (31). The latest global natural tile run (468) ended when its GitHub-hosted runner received a shutdown signal during generation. The log contains no Python exception or data-validation failure. The run produced no natural-world artifact. GitHub has reported similar runner shutdowns on Ubuntu 26.04 and identified Ubuntu 24.04 as a safe fallback; the workflow is now pinned to Ubuntu 24.04. A fresh build is still required.
- The global camera view now stays top-down in the orthographic phase and tilts toward the perspective angle during close zoom. The terrain shader no longer invents snow from elevation alone.
- The synthetic preview is disabled by default. It must not cover real streamed terrain.

## Important gaps

- `Data/Manifests/world-terrain.json` is a bootstrap manifest. It contains no production terrain tiles.
- The latest ETOPO artifact has passed full RGHT file verification and the 1.5 GB data limit. The Android job can download it after a current natural-world artifact has passed validation and is available.
- The StreamingAssets reader is implemented, but it has not been compiled or tested in Unity on Android. There is no persistent tile cache yet.
- Unity EditMode tests have not run. The safe license probe (run `50337147036`) confirmed that `UNITY_LICENSE`, `UNITY_EMAIL`, and `UNITY_PASSWORD` are all empty. Unity tests and APK builds remain blocked until a valid activation path is available.
- The Unity and Android jobs were skipped in the latest validation run. No Android APK has been built.
- The terrain shader has not yet been compiled by the Unity Editor.
- Device profiling on the target Android phone has not been done.

## Natural-only world scope

The map must contain natural features only. Do not implement or import city, village, settlement, building, road, rail, farm, industrial, or other human-infrastructure layers. Natural layers include terrain landforms, vegetation, forests, grasslands, deserts, tundra, wetlands, rivers, lakes, coasts, snow, ice, glaciers, and volcanic features.

The verified ETOPO package supplies elevation and ocean bathymetry. It does not supply vegetation or biome data. A separate natural-land-cover and hydrography pipeline is required before forests, grasslands, wetlands, and inland water can be treated as data-backed features. Do not claim those features are complete until their source data is integrated and validated.

## Required order of work

1. **Acquire and validate source data.** Keep NOAA ETOPO 2022 as the current global elevation/bathymetry base. Do not use Copernicus GLO-90 or GLO-30 DSM tiles as bare-earth terrain. The RGHT generator rejects known DSM source manifests. Add a regional elevation source only after a documented ground-filtering process removes buildings and vegetation, preserves vertical-datum metadata, and passes independent validation.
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

- An independent `[natural]` trigger is available for the combined global natural data build. It avoids rebuilding the ETOPO terrain package when only natural layers change.

- The natural-only trigger now runs the natural data job without starting another ETOPO build.

- The natural-data workflow uses the validated stream-order filter, GLWD reservoir exclusions, cached source archives, and a dedicated climate provenance manifest. The forest layer now requires both unmanaged class 11 and GHM score exactly 0.0, including forest-only tiles.

- The Köppen-Geiger 1991-2020 1 km COG is a CC BY 4.0 climate source with a dedicated provenance manifest. The generator and manifest validator enforce a tundra rule based on observed moss/lichen plus polar climate, and a desert rule based on observed bare ground plus arid climate and exactly zero GHM score. The source-manifest unit test and repository validation passed; global tile output is running.

- Final natural overlay build trigger: strict forest-management plus GHM screening, GLWD v2 natural water/wetlands, HydroRIVERS filtering, and the manifest-backed 1991-2020 Köppen-Geiger source.
