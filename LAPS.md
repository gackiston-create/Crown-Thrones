# REGNARIS Development Laps

Branch: `agent/visual-baseline-instrumentation` (created from `agent/regional-preview-self-trigger`; never based on `main`).
Scope: repository, terrain data pipeline, mesh geometry, camera, shaders, rendering and delivery.

## Counters

- Package A (photorealistic graphics + true 3D geometry): **8** (ordinal only; no quota or target)
- Package B (bug-fixing): **8** (ordinal only; no quota or target)
- Package C (render generation and delivery reliability): **10** (ordinal only; no quota or target)

## Baseline (not counted as a lap)

- Run: [#63](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50500677520)
- Result: successful Unity render; three 1600x900 PNGs uploaded.
- Artifact: [REGNARIS-Unity-Perspective-Previews](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50500677520/artifacts/17314677499)
- Automated image checks passed, but visual inspection found substantial remaining quality gaps: soft/blurred terrain detail, weak apparent relief at regional scale, broad flat areas and a lack of convincing photorealistic material/lighting. Automated checks currently measure coverage and coarse image statistics, not actual geometric fidelity or perceptual realism.
- This run predates this ledger and does not satisfy the full lap cycle, so it is baseline evidence only.

## Lap log

### Package A, Lap 001: higher-resolution elevation mesh and stronger relief
- Change: regional RGHT terrain sampling increased from 257x257 to 513x513; preview vertical exaggeration increased from 2x to 3x.
- Workflow: [Run #66](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50501667389), both terrain generation and Unity rendering succeeded.
- Artifact: [REGNARIS-Unity-Perspective-Previews](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50501667389/artifacts/17315257412).
- Inspection: all three 1600x900 images exist and automated validation passed. The Alps render exposes more pronounced ridge/valley relief; however, terrain still has a soft, swollen appearance, the Aegean coastline/islands remain coarse, and there is no convincing photorealistic surface material. This is a measurable geometry/preview improvement, not completion of the visual target.



### Package A, Lap 002: upgrade source elevation data to 30 arc-seconds
- Change: the NOAA ETOPO regional downloader now requests the 30-arc-second grid instead of the 60-arc-second grid; tile output remains 513x513.
- Workflow: [Run #68](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50502480517), both jobs succeeded.
- Artifact: [REGNARIS-Unity-Perspective-Previews](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50502480517/artifacts/17315224817).
- Inspection: all three renders passed automated validation. Pixel comparisons against lap 001 show measurable changes (Alps MAE 3.955, Greece 1.307, Caucasus 2.377 on 8-bit RGB). The Alps/Greece surfaces show slightly finer terrain variation, but the improvement is modest and the overall material/geometry still falls short of photorealism. The report/manifest attribution remained at 60 arc-seconds because the workflow metadata and renderer report were stale at that commit; this provenance bug is being corrected in the next run. This lap is counted for the actual source-data upgrade, not for the metadata.



### Package B, Round 001: repair preview provenance patch application
- Root cause: the report hunk in `patches/regnaris-fixes.patch` contained malformed context/escaping, and a duplicate direct source edit made the patch non-applicable. The workflow failed at `git apply --check` before Unity could run.
- Fix: restored the upstream source line so the patch is the single source of the preview report change, repaired the unified-diff hunk and its newline escaping, and kept the 30-arc-second attribution in the applied output.
- Verification: [Run #79](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50504068506) completed successfully; both jobs succeeded and the Unity render stage completed.

### Package C, Round 001: verify end-to-end render and artifact delivery after patch repair
- [Run #79](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50504068506) completed both NOAA terrain generation and Unity rendering, then passed all three image validations and uploaded the five-file preview artifact.
- Artifact: [REGNARIS-Unity-Perspective-Previews](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50504068506/artifacts/17316311900).
- Output report now correctly states NOAA ETOPO 2022 30 Arc-Second, RGHT zoom 6 at 513x513, TerrainTileMeshFactory (Burst, Mercator-corrected), 3x vertical exaggeration, and the actual OpenGLCore/llvmpipe device. All three PNGs are 1600x900; automated checks report no problems.
- Visual review remains mandatory for future A laps: passing image heuristics is not proof of photorealism. The preview still needs major material, lighting, fine-scale geometry and coastline work.

### Interrupted-session recovery
- Re-read this ledger and remote branch history after reconnecting. The last completed visual-improvement lap remains Package A Lap 002. Failed Runs #75-78 were debugging attempts and were not counted. Run #79 is the successful repair/verification run recorded above.


### Interrupted-session recovery: runs #81-82 and native 1025 validation fix
- Re-read the remote ledger and branch history. The last completed visual-improvement lap remains Package A Lap 002; the Package A Lap 003 commit is present but its first workflow attempt did not complete.
- Run [#81](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50504716228) failed during RGHT generation because the generator still capped resolutions at 513 while the workflow requested 1025. No render was produced; not counted.
- Run [#82](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50504817912) generated 208 tiles at 1025x1025 successfully, but manifest validation rejected the same resolution because its independent maximum was still 513. Unity was skipped; not counted.
- Fix committed in [1e5efbf](https://github.com/gackiston-create/Crown-Thrones/commit/1e5efbf69d43e1f4b91be7e79b95ad23d739b8298b279fa3e881ab6aa1d78b10): raise the generator and manifest validator limits to 1025. Added boundary tests in [b625ab8](https://github.com/gackiston-create/Crown-Thrones/commit/b625ab81a510ae00191a26a2e3ca564f9e392e77ef61001cd7497c0e75565c45), asserting 513 and 1025 are accepted and 2049 is rejected.
- These are recovery/debugging changes, not a completed visual-improvement lap. Package counters remain A 2/100, B 1/~10, C 1/~10.
- Remote GitHub branch history and contents were inspected. There is no persistent local checkout exposed in this session, so a local working-tree `git status` cannot be truthfully reported; the remote branch consists of committed GitHub objects.



- Follow-up Run [#83](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50504972353) passed terrain generation and full file verification (208 tiles, 1025x1025), but Unity rejected the tile before mesh construction: `HeightTileFileReader.MaximumRuntimeResolution` was still 513. No preview artifact was produced; Package A Lap 003 remains incomplete.
- Fixed the final runtime guard in [ac7c5aa](https://github.com/gackiston-create/Crown-Thrones/commit/ac7c5aa9ea6f86aa962611e762377de6bbf05436f40a3bb709768e9790764485), raising the Unity RGHT reader ceiling to 1025, and added an Editor regression test that decodes a real 1025x1025 RGHT payload in [4a9d983](https://github.com/gackiston-create/Crown-Thrones/commit/4a9d9833c07659a85fcaa915330cb91b3b9a1ef970ad35c78ed68c534c449987). The failed render is recorded as debugging, not as a completed lap. Counters remain A 2/100, B 1/~10, C 1/~10.



### Package A, Lap 003: match terrain mesh density to the 30-arc-second source DEM
- Change: regional RGHT tiles raised from 513x513 to 1025x1025 so the mesh can represent the native NOAA 30-arc-second elevation sampling with less spatial undersampling.
- Supporting pipeline changes: generator and manifest validator resolution ceilings raised to 1025; Unity RGHT reader runtime ceiling raised to 1025. The first attempt exposed two downstream 513-sample guards, which were repaired before the successful render.
- Workflow: [Run #87](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50505598278), both NOAA generation and Unity rendering succeeded. Duplicate validation run [#86](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50505579352) also completed successfully.
- Artifact: [REGNARIS-Unity-Perspective-Previews](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50505598278/artifacts/17316961840); source terrain artifact size approximately 597 MB.
- Inspection: all three 1600x900 images passed automated validation. Compared with the 513x513 render from Run #79, RGB mean absolute differences were Alps 4.070, Greece 1.877 and Caucasus 3.222; 24.2% to 46.6% of pixels changed by more than two levels. Alps terrain features are visibly crisper and more finely resolved, though the current procedural material and lighting still look synthetic and the relief has some sharp/faceted texture. This is a genuine mesh sampling improvement, not a claim of photorealism.

### Package B, Round 002: remove all 513-sample runtime/manifest bottlenecks
- The 1025-sample rollout first failed at the generator ceiling (Run #81), then at manifest validation (Run #82), and then at the Unity reader guard (Run #83). These were successive layers of one compatibility defect, not completed laps.
- Generator, manifest validator and runtime RGHT reader now consistently accept 2^n+1 tile dimensions up to 1025. Run #87 confirms successful decode and render at 1025x1025.

### Package C, Round 002: verify high-resolution terrain delivery
- Run #87 completed data generation, artifact transfer, Unity mesh generation, image validation and preview upload. Three preview PNGs plus report/quality metadata were delivered in artifact [17316961840](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50505598278/artifacts/17316961840).
- The 1025x1025 source terrain archive is approximately 597 MB. Rendering takes materially longer than the 513 grid, but completed successfully on the hosted runner. Keep this cost visible when later optimizing APK/runtime memory and download size.


### Package A, Lap 003: native-resolution 1025x1025 terrain geometry
- Change: upgraded the zoom-6 terrain mesh input from 513x513 to 1025x1025, matching the higher-resolution NOAA ETOPO 30-arc-second source. The full generation, manifest, RGHT decoder, and Unity reader limits now agree at 1025.
- Successful verification: [Run #87](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50505598278). Both jobs succeeded. NOAA generation and full per-tile checksum/header/DEFLATE/CRC verification passed for 208 tiles; Unity built nine meshes for each of three regions and rendered all three screenshots.
- Render artifact: [REGNARIS-Unity-Perspective-Previews](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50505598278/artifacts/17316961840).
- Inspection: all PNGs are 1600x900 and pass image validation. The Alps and Caucasus now show substantially sharper, visibly volumetric ridge/valley structure than the 513-resolution baseline; the Greece render has more defined islands and relief. This is a real geometry-detail improvement. Remaining gaps are substantial: the terrain is still monochrome/shaded-relief rather than photorealistic, broad flat/NoData-looking patches and coastline transitions need investigation, and the surface lacks convincing rock/soil/vegetation materials. No claim of photorealism is made.
- Diagnostics: all three images report coverage 1.000; luma standard deviation 21.18 / 23.22 / 22.71; speckle 0.016 / 0.008 / 0.013; banding 0.033 / 0.025 / 0.032; coherence 0.815 / 0.944 / 0.894. All quality checks passed.
- Report confirms NOAA ETOPO 2022 30 Arc-Second, EGM2008, RGHT zoom 6 at 1025x1025, TerrainTileMeshFactory with Burst and Mercator correction, 3x vertical exaggeration, OpenGLCore/llvmpipe. These metrics validate render integrity, not perceptual realism.

### Package B, Round 002: align Unity RGHT reader with 1025 source tiles
- Root cause: the generator and manifest validator accepted 1025x1025, but `HeightTileFileReader.MaximumRuntimeResolution` still rejected any tile above 513, causing Run #83 to fail before mesh creation.
- Fix: raised the Unity runtime reader limit to 1025 and added an Editor regression test that builds and decodes a 1025x1025 RGHT payload.
- Verification: [Run #87](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50505598278) successfully rendered all three regions from 1025 tiles. The Editor test source compiled as part of the project import; this workflow does not execute the Unity Test Runner, so the test itself is not claimed as executed.

### Package C, Round 002: verify full-resolution render and artifact delivery
- [Run #87](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50505598278) and duplicate [Run #86](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50505579352) both completed successfully with successful terrain and Unity jobs. Run #87 used the later commit including the 1025-reader regression test.
- Run #87 uploaded a 4,841,230-byte render ZIP (artifact ID 17316961840). Downloaded and inspected the ZIP: it contains three non-empty PNGs, `preview-report.txt`, and `render-quality.json`. All PNGs opened successfully and were 1600x900. The report and metrics were inspected directly.
- The two runs were overlapping duplicate checks, not sequential stability runs. Additional sequential delivery checks remain for the final C package.

### Recovery note: Run #83
- Run [#83](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50504972353) successfully generated and verified 1025x1025 source tiles, but failed in Unity because the runtime RGHT reader limit was still 513. This failure was corrected and is covered by Package B Round 002; it is not counted as a completed lap.



### Package A, Lap 004: move procedural material detail into the visible continental scale
- Change: lowered the world-space procedural detail frequency from 0.0012 to 0.00016 and increased its strength from 0.055 to 0.10. The original frequency was mostly filtered out by the shader's pixel-footprint fade at continental camera distances.
- Verification: [Run #91](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50506350250) completed both jobs successfully and uploaded artifact [17317296699](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50506350250/artifacts/17317296699).
- Inspection: all three 1600x900 renders passed validation. Pixel comparison against Run #87 shows real but subtle changes (MAE: Alps 0.844, Greece 0.456, Caucasus 0.879 RGB levels). Luminance spread changed slightly; the current images still read primarily as shaded relief, so this is a small material-detail improvement rather than photorealism.

### Interrupted shader-patch recovery: Runs #92-93
- Run [#92](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50506355581) failed at patch application because Package A Lap 004/its follow-on material edit inserted new shader code inside a hunk that the CI patch still attempted to replace.
- Run [#93](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50506428772) confirmed the same conflict. Neither run reached Unity or produced a render; neither counts as a completed A lap.
- Recovery: moved the filtered-detail shader changes from the CI-only patch into the actual runtime `WorldTerrain.shader`, and removed that shader's diff block from `patches/regnaris-fixes.patch`. This makes the runtime game and preview use the same shader and prevents the patch from rewriting already-edited shader code. Run #94 is the end-to-end verification of this repair and the mineral/soil color response change; B Round 003 is not counted until that run passes.



### Material experiment after Lap 004: mineral/soil color response (not counted)
- Commit [f7592ce](https://github.com/gackiston-create/Crown-Thrones/commit/f7592ceede953070318792eb90739d602a7b5b6fc7abd8d1d65766e4b6aad8cb) added continuous world-space mineral/soil tint variation and a slight slope darkening response.
- Run [#94](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50506433409) successfully rendered the change. Pixel differences versus Run #91 are substantial (MAE: Alps 6.018, Greece 2.733, Caucasus 5.386).
- Visual inspection shows the color breakup is too mottled/blocky on broad low-relief areas and does not yet read as convincing natural material. The render passes structural checks, but the visual result is not accepted as an improvement. This experiment is explicitly **not counted** toward Package A; it becomes a material artifact to correct in a later iteration.

### Package B, Round 003: remove conflicting shader patch hunk
- Root cause: shader edits were being made in the real runtime source while the CI patch independently rewrote the same shader section. This made patch application fragile and caused Runs #92 and #93 to fail before rendering.
- Fix: moved the CI-required filtered-detail shader behavior into the actual runtime `WorldTerrain.shader` and removed the duplicate shader diff from `patches/regnaris-fixes.patch`. The game and preview now share the same shader implementation instead of depending on a second, overlapping copy.
- Verification: [Run #94](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50506433409) applied the remaining patch successfully, generated and verified terrain, completed all three Unity renders, passed all image checks, and uploaded the render artifact.

### Package C, Round 003: verify output after shader-patch restructuring
- [Run #94](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50506433409) completed successfully. Downloaded artifact [17317277712](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50506433409/artifacts/17317277712) (5,348,054 bytes) and verified the ZIP contains three valid 1600x900 PNGs, `preview-report.txt`, and `render-quality.json`.
- All three images opened and passed the render validator. The report identifies 30-arc-second ETOPO, 1025x1025 RGHT tiles, Burst/Mercator mesh generation, and the actual graphics device. This verifies delivery after the shader and patch restructuring.



### Package A, Lap 005: soften procedural mineral tint transitions
- Change: widened the mineral blend transition and reduced the cool-rock/warm-soil tint amplitudes to avoid hard, blocky color patches on low-relief terrain.
- Verification: [Run #97](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50507136226) completed both workflow jobs successfully. The three 1600x900 images passed the render-quality validator and the ZIP artifact [17317521829](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50507136226/artifacts/17317521829) was downloaded and inspected.
- Visual comparison against Run #94 shows the mottled mineral patches are less aggressive (MAE: Alps 3.064, Greece 1.670, Caucasus 3.126). The surface still lacks real albedo/roughness/vegetation texture and is not yet photorealistic, but the obvious color breakup is softened without breaking geometry or delivery.

### Package C, Round 004: verify output after material shader adjustment
- [Run #97](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50507136226) completed terrain generation, RGHT verification, Unity rendering, image validation and artifact upload.
- Downloaded artifact [17317521829](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50507136226/artifacts/17317521829) and verified it contains three non-empty, readable 1600x900 PNGs plus the report and JSON quality metrics. All three validator results contain no problems.



### Package B, Round 004: remove aliased mineral tint artifact
- The first mineral/soil tint experiment produced unnatural blocky mottling, even after the transition was softened. Commit [a1cd046](https://github.com/gackiston-create/Crown-Thrones/commit/a1cd046e388a4eaacb22e09b9f71df8c615455045604c93a0c2a73dbf00e92f7) removed the aliased color-mask blend while retaining filtered, continuous low-amplitude world-space surface detail and slope response.
- Verification: [Run #98](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50507174858) completed both jobs successfully. Visual inspection of all three 1600x900 renders confirms the blocky cool/warm color patches are gone; all automated image checks pass.

### Package C, Round 005: verify artifact after visual regression repair
- [Run #98](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50507174858) successfully generated terrain, rendered three regions, validated images and uploaded artifact [17318190137](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50507174858/artifacts/17318190137).
- Downloaded and inspected the archive. It contains three valid 1600x900 PNGs and the report/quality JSON; all images open and pass validation. This confirms the output remains deliverable after reverting the problematic material tint.



### Package A, Lap 006: lower perspective camera pitch to expose terrain volume
- Change: lowered the perspective camera pitch from 42° to 32°. This changes the viewing geometry, not the underlying DEM, to expose more of the terrain's vertical profile and create a visible distant horizon.
- Verification: [Run #100](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50507821462) completed both jobs successfully. Unity rendered all three regions with nine 1025x1025 terrain meshes per region.
- Inspection: the three images show a clearer horizon and stronger near-to-far depth than the 42° baseline. Coverage is 0.870-0.874 because the upper frame now contains real sky/background instead of being filled entirely by terrain; all quality checks still pass. The lower pitch improves the perception of 3D relief, although the surface material remains stylized and the map is not photorealistic.

### Package C, Round 006: verify lower-pitch camera render delivery
- [Run #100](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50507821462) successfully generated the 1025x1025 terrain, rendered and validated three 1600x900 PNGs, and uploaded artifact [17317878311](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50507821462/artifacts/17317878311).
- Downloaded and inspected the ZIP, report and quality JSON. All three PNGs open correctly and pass the validator; the report identifies the expected 30-arc-second ETOPO source and 3x preview relief.




### Package A, Lap 006: lower the perspective camera pitch to expose actual terrain depth
- Change: reduced the perspective camera pitch from 42° to 32°. This moves the preview away from a near-top-down shaded-relief presentation and exposes more side-facing terrain slopes and a visible horizon.
- Workflow: [Run #100](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50507821462), both terrain generation and Unity rendering succeeded.
- Artifact: [REGNARIS-Unity-Perspective-Previews](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50507821462/artifacts/17317878311).
- Inspection: all three 1600x900 images passed validation. Alps and Aegean previews now show a clear horizon and more convincing 3D perspective; the Aegean terrain/islands read as raised landforms rather than a flat relief plate. The lower pitch leaves some sky/background in frame and reduces image coverage to approximately 0.87, which is an intentional composition trade-off to show depth. The material still is not photorealistic and coastlines remain coarse.

### Package C, Round 006: verify lower-pitch render and artifact integrity
- Run #100 completed terrain generation, RGHT verification, Unity rendering, all image checks and artifact upload.
- Downloaded artifact [17317878311](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50507821462/artifacts/17317878311); verified all three PNGs and the report/quality JSON. All images are 1600x900 and open correctly. Coverage is 0.872 / 0.874 / 0.870; the lower coverage is the expected horizon/sky composition rather than a failed render.


### Package A, Lap 007: add directional wave normals and controlled water highlights
- Change: the water shader now derives a continuous normal from two analytic wave gradients, uses a view-dependent Fresnel response, and adds restrained directional specular highlights. The follow-up tuning reduced normal amplitude and specular strength to avoid subpixel glints.
- Verification: [Run #111](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50510074548) completed successfully. The Greece/Aegean render shows directional wave bands and more readable water surface response; all three images passed validation. The water remains stylized rather than physically complete, but it is no longer a featureless flat fill.

### Package B, Round 005: remove overlapping water-shader CI patch
- Root cause: after the water shader was improved in the runtime source, the CI patch still attempted to rewrite the same water depth-blend line. Runs #105-106 failed before Unity could complete.
- Fix: removed the duplicate water-shader hunk from `patches/regnaris-fixes.patch`, leaving the runtime shader as the single source of truth.
- Verification: Run #107 reached Unity and generated all three images, proving the patch conflict was removed. Its image-quality step then exposed a separate speckle regression, addressed in Round 006.

### Package B, Round 006: revert noisy analytic terrain-normal experiment
- Experiment: replaced `Mesh.RecalculateNormals` with per-grid central/one-sided derivatives to reduce tile-edge normal bias. Runs #104 and #107 showed Alps speckle rising from 0.019 to 0.021; a five-point derivative experiment in Run #109 increased speckle further to 0.026 (Alps) and 0.023 (Caucasus).
- Fix: reverted the custom normal stencils and their unexecuted regression test, restoring the proven `RecalculateNormals` path.
- Verification: [Run #111](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50510074548) passed all three image checks with speckle 0.019 / 0.010 / 0.016. The custom-normal experiment is rejected and is not counted as an A lap.

### Package C, Round 007: verify render after water and mesh-normal recovery
- [Run #111](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50510074548) successfully generated 1025x1025 terrain, rendered all three regions, passed image validation, and uploaded artifact [17318432819](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50510074548/artifacts/17318432819).
- Downloaded and inspected the artifact. All three PNGs are non-empty 1600x900 images; report and quality JSON are present; each image opens and passes the validator.



### Package C, Round 008: preserve diagnostic images independently of validation
- Change: the regional-preview workflow now uploads a diagnostics archive immediately after Unity has produced the PNGs, before running the perceptual quality validator. A later validation failure can no longer erase access to the raw rendered evidence.
- Verification: [Run #112](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50510108343) completed successfully and uploaded both diagnostics artifact [17319130812](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50510108343/artifacts/17319130812) and final artifact [17319215535](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50510108343/artifacts/17319215535).
- Downloaded and inspected both ZIPs. The diagnostics archive contains all three non-empty PNGs and the preview report; the final archive additionally contains `render-quality.json`. SHA-256 hashes of the three PNGs match exactly between both artifacts. All three images are 1600x900 and the final validator reports no problems. This closes the gap observed in Runs #104-109, where a quality-check failure prevented access to the just-rendered images.



### Package B, Round 007: correct NOAA ETOPO regional provenance metadata
- Root cause: the regional downloader fetched the 30-arc-second NetCDF endpoint and wrote `resolutionArcSeconds: 30`, but its GeoTIFF `SOURCE` tag and `dataset` field still incorrectly identified the product as 60 arc-seconds.
- Fix: introduced one canonical `DATASET_NAME` and `RESOLUTION_ARC_SECONDS` constant and used them consistently for the GeoTIFF tags and source manifest. Added unit tests that assert the 30s URL, attribution, dataset name and resolution stay aligned.
- Verification: [Run #116](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50510876649) completed both jobs successfully. The report in the downloaded artifact confirms NOAA ETOPO 2022 30 Arc-Second, 1025x1025 RGHT tiles, EGM2008 and CC0; all three images pass validation.

### Package C, Round 009: verify render artifact after source-metadata correction
- [Run #116](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50510876649) completed terrain generation, Unity rendering, diagnostics upload, image validation and final artifact upload.
- Downloaded artifact [17318543595](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50510876649/artifacts/17318543595), opened all three 1600x900 PNGs and checked `preview-report.txt` and `render-quality.json`. All quality problem lists are empty, and the report now consistently attributes the source as 30 arc-seconds.



### Run #120: validate the water eye-depth correction (not counted)
- Commit [3331026](https://github.com/gackiston-create/Crown-Thrones/commit/33310262869065af4389d3cc540fc252c45f7390b2bd97e2e9a4ac098ba36e09) changed the water shader to pass view-space water depth explicitly instead of reading `SV_POSITION.w`.
- Run [#120](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50511644049) completed successfully. NOAA terrain generation and full RGHT verification passed; Unity rendered all three regions; all PNGs were 1600x900; diagnostics and final artifacts uploaded.
- Downloaded and opened all three images. Pixel comparison against Run #118 shows no perceptible change (MAE 0.0000 Alps, 0.0148 Greece, 0.0049 Caucasus; no pixels differ by more than two RGB levels). The shader change is effectively equivalent in this camera/render path and does not demonstrate a visual improvement, so it is **not counted** as Package A or B.
- Artifact: [REGNARIS-Unity-Perspective-Previews](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50511644049/artifacts/17319806674). Archive is 4,219,165 bytes and contains three readable 1600x900 PNGs, report and quality JSON. All automated checks passed. The water still reads as a stylized flat teal plane with visible repeated wave bands; convincing seabed depth coloration is not yet demonstrated.
- Non-fatal runner noise: XKB key-symbol warnings, Unity license-return warning, and Node 20/deprecation notices. Unity render and artifact upload succeeded despite these messages.



### Package A, Lap 008: shade water from actual seabed depth
- Change: replaced wave-driven fake depth coloring with a screen-space opaque-depth sample beneath the transparent water plane. The shader converts scene depth to eye depth and blends shallow/deep water using the actual seabed distance; the URP renderer now requests a depth texture.
- Verification: [Run #118](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50510924136) completed successfully. Compared with Run #116, the Greece/Aegean image changed materially (RGB MAE 8.658; 43.5% of pixels changed), with a more coherent shallow/deep water color response. Alps remained pixel-identical and Caucasus changed modestly (MAE 0.746), consistent with their limited visible water area. All three images passed validation.
- The bathymetry shading is an improvement, but the sea still lacks full physical reflection/refraction and the terrain still needs realistic albedo textures.

### Package B, Round 008: pass true water-surface eye depth to the bathymetry shader
- Root cause: the first depth-shading version used the fragment `SV_POSITION.w` value as the water surface eye depth, which is not a reliable semantic for view-space distance.
- Fix: the vertex shader now computes `-TransformWorldToView(positionWS).z` and passes it as a dedicated interpolator; the fragment shader subtracts this from the sampled scene eye depth.
- Verification: [Run #120](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50511644049) compiled and rendered all three regions successfully; all image quality checks passed. Pixel differences versus Run #118 were very small (MAE 0.015 Greece, 0.005 Caucasus, 0 Alps), so this is primarily a correctness/robustness fix rather than a claimed visual upgrade.

### Package C, Round 010: verify depth-texture and corrected-depth render delivery
- [Run #120](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50511644049) completed terrain generation, Unity rendering, pre-validation diagnostics upload, image validation and final artifact upload.
- Downloaded artifact [17319806674](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50511644049/artifacts/17319806674). Verified three readable 1600x900 PNGs, preview report and quality JSON. All problem lists are empty. The report confirms the 30-arc-second NOAA source, 1025x1025 RGHT and current renderer configuration.



### Run #123: test a filtered fine-scale terrain material octave (not counted)
- Commit [3d01a71](https://github.com/gackiston-create/Crown-Thrones/commit/3d01a717dbe86c32947e41797c0923c1b0ca5326e63e038f1f2d8d0d0b2f1145) added a third, higher-frequency world-space mineral-detail octave with a pixel-footprint fade intended to add foreground grain without regional aliasing.
- Run [#123](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50513034260) completed successfully. Both terrain generation and Unity rendering succeeded; all three PNGs were 1600x900; diagnostics and final render artifacts were uploaded.
- Downloaded and inspected the three renders. Against Run #120, the image MAE was only 0.105-0.140 RGB levels, no pixels changed by more than two levels, and the quality metrics were effectively unchanged. The new octave was almost entirely filtered out at this camera scale, so it did not create a visible material improvement. This experiment is **not counted** as Package A.
- Artifact: [REGNARIS-Unity-Perspective-Previews](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50513034260/artifacts/17319523805), 4,209,144 bytes; ZIP inspected and all three images opened. The terrain remains too uniform and stylized. The next material iteration should alter actual lighting response or use real land-cover/albedo data rather than adding another imperceptible color-noise octave.
- Non-fatal warnings included unsupported unused URP built-in shaders, XKB symbols, Unity license-return, and Node deprecations. They did not prevent successful render or delivery.


A lap is counted only after a code/data improvement is committed, its workflow finishes, the produced images/logs are inspected, and the result is recorded here.

### Blender tool evaluation: superseded by production integration
- Initial smoke evidence: [Run #4](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50522258033) verified Blender 4.0.2, a 16,641-vertex displaced mesh, native .blend save/reopen and GLB export/reimport.
- The earlier decision to keep Blender outside the Unity render job was later superseded. Runs #160-163 integrated real NOAA RGHT center tiles through Blender FBX into the Unity regional renderer.
- Run [#163](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50526850546) confirms all three Blender FBX meshes loaded in Unity (263,169 vertices each) and all three regional images rendered. The workflow ended at image-quality validation: the Alps luma standard deviation was 5.963 against a threshold of 6.0; Greece and Caucasus passed. This is a quality gate failure, not a Blender/Unity import failure.
- Blender is now a production geometry stage for regional preview, with FBX for Unity and GLB for independent interchange validation.


## Graphics environment and transition-test integration (in progress; not counted as a visual lap)

- Working branch remains `agent/regional-preview-self-trigger`; no changes are made to `main`.
- Re-read this ledger, the branch tip/history, setup script, render workflow and CI scripts before continuing. `setup.sh` already existed; it is the reproducible Debian/Ubuntu installer and `--ci` / `--check` verifier.
- Run [#308](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50530863232): NOAA terrain generation succeeded. The graphics-tool smoke test passed ImageMagick, Pillow, OpenCV 5.1.0, scikit-image SSIM (0.98279 on a controlled shifted-image pair), LPIPS/AlexNet (0.08140), Trimesh (162 vertices), MeshLab (162 vertices), glTF Validator, gltf-transform and FFmpeg/libx264. Blender generated all three real RGHT center meshes (263,169 vertices each); Trimesh/MeshLab/glTF validation passed with zero glTF errors/warnings.
- Run #308 exposed an ordering defect: the OIDN step ran before the Blender PNG smoke render existed. Workflow steps were reordered so the headless Blender render runs first, followed by OIDN processing. The Blender smoke renderer was changed to Blender 4.0's supported Eevee engine; it no longer assumes the Cycles OIDN enum exists.
- The next Blender smoke attempt exposed a missing headless EGL runtime (`libEGL.so.1`). Added `libegl1` and `libegl-mesa0` to both `setup.sh` and the standalone Blender smoke workflow. Removed the unused standalone OIDN CLI download; the pipeline uses the tested `pyoidn` binding directly through `Tools/ci/denoise_image_oidn.py`.
- The Unity transition capture is implemented in `Assets/Regnaris/Editor/RegionalPreviewRender.cs`: 61 Unity Editor RenderTexture frames at 960x540, a smoothstep zoom, hybrid orthographic-to-perspective camera blend, per-frame render timing/FPS and camera coordinates. `Tools/ci/validate_transition_video.py` measures adjacent-frame SSIM, Farneback optical flow, LPIPS, frame integrity and render timing; creates 0/25/50/75/100% keyframes; encodes H.264 with FFmpeg and verifies the MP4.
- The current regional workflow uploads transition MP4, PNG sequence, keyframes, timing CSV and metrics JSON/CSV as a dedicated artifact. Unity Recorder package and Unity Hub are not added: the existing licensed GameCI Unity Editor batch invocation captures frames directly, so a separate Recorder/Hub installation would duplicate functionality and increase runner size.
- CC0 material download from Poly Haven and ambientCG completed in Run #308. Actual end-to-end render after the EGL/OIDN ordering fixes remains pending; do not mark the environment ready or count a visual lap until the new full workflow completes and the video/keyframes are inspected.


### Visual inspection finding from the first complete graphics-toolchain run
- Full workflow [#316](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50531624200) completed successfully. The three Unity PNGs passed the existing automated checks; the 61-frame transition MP4, 5 keyframes, timing data and metrics were uploaded as artifact [17326714933](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50531624200/artifacts/17326714933). Blender/mesh validation and OIDN output were included in artifact [17327452561](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50531624200/artifacts/17327452561).
- Transition measurements: adjacent SSIM mean 0.7091 / minimum 0.5204; Farneback flow mean 3.318 px/frame, p95 mean 11.475 px/frame, maximum mean flow 7.671, maximum flow acceleration 0.636; adjacent LPIPS mean 0.01064 / max 0.02319. 61 frames at 960x540, H.264 30 FPS, 2.033 s. Mean Unity capture render time 1740 ms (0.887 capture FPS), p95 2857 ms, minimum 0.337 FPS. No black/blank/burnt frames detected.
- Downloaded the transition artifact and opened all five keyframes. This visual inspection caught a serious defect missed by image heuristics: the terrain disappears toward the final perspective state and the camera ends over the sea. The regular Alps screenshot shows the same large central water area, despite passing coarse image checks.
- Root cause found in `RegionalPreviewRender.LoadBlenderTerrainMesh`: Blender's FBX exporter already converts native Z-up geometry to Unity Y-up because it exports with `axis_up="Y"`, but Unity code applied a second Y/Z swap and reversed triangle winding. That made elevation horizontal and northing vertical, so the water plane visually covered the terrain. Removed the redundant axis swap and winding reversal in commit [4a57428](https://github.com/gackiston-create/Crown-Thrones/commit/4a57428f55511719c80ac297d6d1de32901c20af9d246f9ef8bbc1acf29e7de4). The next full run must prove the terrain remains centered through the transition; until then the environment is not declared ready and no visual lap is counted.


### Unity FBX basis verification and second correction
- The first correction attempt was rejected by the next Unity run [#333](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50533312321): Unity reported imported FBX bounds `(626172.10, 626172.10, 19664.96)`, proving the actual ModelImporter mesh data still arrived as east/north/elevation (Z-up), despite the FBX export axis metadata. This is stronger evidence than assuming the FBX axis settings were baked into vertex coordinates.
- Replaced the unconditional reflection with bounds-based basis detection. When the imported mesh is Z-up, vertices are converted to Unity east/elevation/north; winding is corrected only if measured normals point down. The horizontal origin is normalized to the tile southwest corner, then footprint, vertical extent, and normals are validated. Commit [08d43eb](https://github.com/gackiston-create/Crown-Thrones/commit/08d43ebd2d02107d035a0ea00fb5f891bb2472c9079e957af4ccd8e6788c9f17).
- This correction is still awaiting a successful Unity render and visual keyframe review. Do not mark the transition as fixed based on code alone.


### Production integration extension: CC0 normals and real-data OIDN
- Unity's CC0 PBR importer now imports Poly Haven and ambientCG normal maps as linear NormalMap textures, binds them to the terrain material, and controls their strength explicitly. The terrain shader samples both normal maps through its existing triplanar world-space projections and blends rock/ground normals by the geometry's slope mask.
- Blender's real NOAA RGHT conversion now creates terrain UVs, assigns downloaded CC0 ground/rock albedo, roughness and normal maps to the actual 3D meshes, and renders a Cycles reference image for each of the three production regions.
- The production OIDN stage now denoises those three real NOAA-derived Blender renders. The small procedural OIDN image remains only as an independent runtime smoke test. All rendered and denoised images are retained in the Blender geometry artifact for inspection.
- Verification is pending the next full workflow; no visual-quality lap is counted until the new renders, Unity shader compile, and transition evidence are inspected.


### Toolchain completeness audit and resilient frame capture (2026-12-20; awaiting fresh-run verification)
- Re-read remote LAPS.md, branch history, active workflow and setup script. This session works against GitHub's remote branch; there is no persistent local checkout exposed here, so a local `git status` is not available to assert.
- The Blender CI command now applies the Debian Python module path to the Blender process itself. The earlier command accidentally applied it to `mkdir`, which would not reliably expose system NumPy to Blender.
- Unity transition capture now checkpoints timing data after every PNG and can resume on a retained workspace: it accepts an existing frame only when its PNG signature and 960x540 IHDR are valid and a matching timing row exists. A capture-signature file invalidates stale frames when sequence settings change.
- FFmpeg now encodes H.264, extracts representative frames from that MP4, and checks decoded/source SSIM. ImageMagick validates the decoded dimensions. The metrics JSON records the round-trip measurements.
- The post-Unity stage reruns the graphics smoke suite and validates the actual Blender GLB terrain again with Trimesh, MeshLab/pymeshlab, glTF Validator and glTF Transform. ImageMagick identifies the real Unity and Blender renders. The production OIDN step denoises real NOAA-derived Blender images; the synthetic image remains only an isolated runtime smoke test.
- Node Wrangler is intentionally excluded: it is an interactive graph-editing convenience, while this headless production path builds materials procedurally and never requires the add-on. It is not installed or listed as a required tool. Unity Recorder and Unity Hub remain excluded because the licensed Unity Editor batch job already captures RenderTexture frames directly.
- The environment-ready checklist remains blocked until the corrected complete workflow passes, artifacts are inspected, and the actual versions are captured from the fresh-run logs.


### Full graphics toolchain verification and Unity transition capture (2026-12-20)

- Full end-to-end workflow [Run 50597425624](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50597425624) completed successfully: both NOAA terrain generation and Unity rendering jobs passed; all 28 steps in the Unity job completed without failure.
- The fresh runner executed `setup.sh --ci`, the complete graphics smoke suite, Blender real-data geometry generation, Trimesh/MeshLab/glTF validation, Cycles renders and OIDN denoising, Unity URP batch rendering, post-render validation, and the 61-frame 2D-to-3D transition encoder. Unity batch login/entitlement succeeded using repository Secrets; no credential values are embedded in source.
- Tool versions reported by the successful runner: Blender 4.0.2; FFmpeg 6.1.1; ImageMagick 6.9.12-98; Pillow 13.0.0; OpenCV 5.1.0; scikit-image 0.26.0; PyTorch 2.16.0+cpu; torchvision 0.29.2+cpu; LPIPS 0.1.4; Trimesh 5.2.5; PyMeshLab 2025.7.post1; pyoidn 2.5.1.0. The glTF Validator and gltf-transform CLI both passed real GLB validation; their exact package versions were not emitted in the captured setup summary and are intentionally not guessed.
- Production wiring audit:
  - ImageMagick: post-render image identification and decoded-frame dimension checks in `.github/workflows/regional-preview.yml` and `Tools/ci/validate_transition_video.py`.
  - Pillow: PNG decode, image integrity and image metric preparation in `Tools/ci/graphics_toolchain_smoke.py` / validation scripts.
  - OpenCV: Farneback optical flow for transition motion analysis in `Tools/ci/validate_transition_video.py`.
  - scikit-image: adjacent-frame SSIM and MP4 round-trip SSIM in `Tools/ci/validate_transition_video.py`.
  - LPIPS: perceptual adjacent-frame distance in `Tools/ci/validate_transition_video.py`.
  - OpenImageDenoise (pyoidn): denoises all three actual NOAA-derived Blender Cycles reference renders through `Tools/ci/denoise_image_oidn.py`; procedural image remains a runtime smoke test only.
  - FFmpeg/libx264: encodes the PNG sequence to H.264 MP4, extracts five decoded keyframes for round-trip checks and verifies the video stream.
  - Blender headless: converts real RGHT terrain into FBX/GLB, creates a saved .blend scene and renders production Cycles PNG references in `Tools/ci/blender_rght_to_fbx.py`; the Unity transition itself uses a resumable 61-frame RenderTexture sequence from `Assets/Regnaris/Editor/RegionalPreviewRender.cs`.
  - Trimesh and PyMeshLab: validate actual production GLB topology, bounds and face/vertex counts in `Tools/ci/validate_mesh_assets.py`, before and after Unity rendering.
  - glTF Validator and gltf-transform: validate and inspect all three real regional GLBs in the same mesh-validation stage.
  - Poly Haven and ambientCG CC0 materials: downloaded/cached by `Tools/ci/download_cc0_materials.py`; Blender binds albedo/roughness/normal maps to real meshes; Unity imports and binds PBR textures in `RegnarisProjectSetup.cs` and samples triplanar maps in `WorldTerrain.shader`.
  - Unity Editor batch mode: the licensed Unity 6.0.7f1 editor via GameCI compiles the project, imports Blender FBX and renders all three perspective previews plus the transition frames. A separate Unity Hub and Unity Recorder are unnecessary because this editor path already works and the capture is implemented with RenderTexture.
- Explicit exclusions: Node Wrangler is not installed because it is an interactive graph-editing convenience and the production material graphs are generated procedurally; installing it would not be used by the headless pipeline. Unity Hub and Unity Recorder are also excluded because GameCI's licensed Unity Editor is already installed in the runner and the project capture script writes frames directly. No standalone OIDN CLI is retained; the tested pyoidn binding is the production denoiser.
- Resume reliability: transition PNGs are validated and checkpointed per frame; a signature prevents stale frames from a different capture configuration being reused. GitHub Actions cache restore/save is scoped to the exact commit/run attempt and only restores compatible commit-prefix checkpoints.
- Transition video artifact: [REGNARIS-2D-to-3D-Transition-Video, artifact 17354269586](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50597425624/artifacts/17354269586), 50.9 MB, contains the 61-frame source sequence, 5 keyframes, timing CSV, metrics JSON/CSV and H.264 MP4. MP4 is 960x540, 30 FPS, 2.033 s.
- Transition metrics: adjacent SSIM mean 0.58066 / min 0.46201; Farneback mean flow 4.012 px/frame, mean p95 12.076 px/frame, max mean flow 7.314 px/frame, max acceleration 0.591; adjacent LPIPS mean 0.01621 / max 0.04206. Mean capture render time 3188 ms/frame, p95 4671 ms, average capture rate 0.3395 FPS, minimum 0.2088 FPS. No invalid, black, blank or burnt frames; minimum coverage 0.7045, minimum center-land coverage 0.6825, clipped fraction 0.0. FFmpeg round-trip SSIM against source keyframes mean 0.95201 / min 0.94367.
- Opened and visually inspected the 0%, 25%, 50%, 75% and 100% keyframes and all three Unity perspective previews. The earlier coordinate-basis defect is improved: the final transition frame now contains visible terrain rather than sea-only. However visual inspection found unresolved production defects that automated gates did not catch: conspicuous rectangular tile boundaries/overlap and mismatched terrain-to-water edges in all regions; the Greece and Caucasus views show large ocean gaps between terrain pieces; a dark empty upper band is visible in the perspective previews. The 61-frame transition is technically complete but is not accepted as visually clean.
- The Unity perspective image-quality gate passed all three images (Alps coverage 0.870/luma std 18.772; Greece 0.874/12.565; Caucasus 0.870/16.991). These are coarse integrity metrics, not proof of correct tile adjacency or photorealism. Keep visual QA mandatory.
- Artifacts: [Unity perspective previews 17354558048](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50597425624/artifacts/17354558048), [Unity diagnostics 17354463721](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50597425624/artifacts/17354463721), [Blender geometry/preflight 17353499199](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50597425624/artifacts/17353499199), [NOAA terrain source 17353964535](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50597425624/artifacts/17353964535).
- Environment decision: **READY for repeatable CI graphics work**. Every retained tool is exercised by the main workflow; no required installed-but-unused tool remains. This does not certify visual readiness of the terrain output. Continue Package A at the next lap with priority on tile adjacency, water/terrain masking and camera framing. No lap is counted for the toolchain-only setup.

#### Environment ready

| Tool | Version / status | Production connection |
|---|---|---|
| Blender | 4.0.2 | Real RGHT FBX/GLB conversion and Cycles PNG reference rendering |
| FFmpeg | 6.1.1 | H.264/libx264 encoding, frame extraction and round-trip verification |
| ImageMagick | 6.9.12-98 | Render/decoded image identification and dimensions |
| Pillow | 13.0.0 | PNG decoding and image integrity/metrics support |
| OpenCV | 5.1.0 | Farneback optical flow |
| scikit-image | 0.26.0 | SSIM |
| PyTorch / torchvision | 2.16.0+cpu / 0.29.2+cpu | LPIPS runtime |
| LPIPS | 0.1.4 | Perceptual transition metrics |
| pyoidn / OpenImageDenoise | 2.5.1.0 | Production denoising of real Blender terrain renders |
| Trimesh | 5.2.5 | GLB mesh validation |
| PyMeshLab | 2025.7.post1 | Independent mesh validation |
| glTF Validator | installed, exact version not emitted | Real GLB validation |
| gltf-transform | installed, exact version not emitted | GLB inspection/validation |
| Poly Haven / ambientCG | CC0 downloads, cached | PBR albedo, roughness and normal textures |
| Unity Editor | 6000.7.0f1 | Batch import, shader setup, regional rendering and transition capture |
| Unity Hub / Unity Recorder | excluded | Redundant in the working GameCI + RenderTexture capture pipeline |
| Node Wrangler | excluded | Interactive-only; not used by procedural/headless material pipeline |
| Standalone OIDN CLI | excluded | pyoidn binding is tested and used in production |



### Graphics and vegetation pass 009: single-scale relief, stronger geometry and lighting (2026-12-20; visual verification pending)

- Root-cause audit found that the tracked `TerrainTileMeshFactory.Schedule` already applies row-wise Web Mercator elevation correction, while the external `patches/regnaris-fixes.patch` added a second correction inside Burst. The regional-preview workflow applied this patch at runtime, so Unity neighbour tiles were corrected twice while Blender's centre tile was corrected once. This explains a deterministic centre/neighbour vertical-scale mismatch.
- The same external patch disabled URP main-light shadows. The terrain shader also calculated diffuse lighting before applying PBR normal maps and did not request a shadow coordinate, so normal maps could not shape diffuse light and terrain received no directional shadows.
- Integrate camera depth/aspect fixes and the terrain-height ceiling into tracked source. Remove runtime patch application so the committed source is exactly what CI compiles and renders.
- Add a conservative 3x3 local-prominence/ruggedness filter: sharpen only existing high-relief peaks and valleys, preserve low-relief rounded hills, cap displacement at 120 m, preserve NoData, and fade to zero at tile edges. Blender and Unity use mirrored implementations.
- Raise preview geometry from 513x513 to full 1025x1025 source sampling and vertical exaggeration from 3x to 4x. Improve direct lighting, directional shadows, PBR normal response, and natural-forest canopy breakup driven by the verified natural-cover mask.
- Add automated tests for hill preservation, peak sharpening, NoData and tile-edge behavior, plus render-image checks for blank, flat, noisy and banded output.
- This pass is not counted as a completed visual-quality lap until fresh Unity renders are visually inspected. The regional-preview workflow still does not package the natural-cover mask, so forest canopy shading is implemented for runtime tiles with valid masks but is not yet visually certified in these preview images. No individual 3D tree instancing is claimed in this pass.


### Graphics/vegetation pass 010: runtime-equivalent terrain, summit-only relief and instanced forests (2026-12-20; verification pending)
- Unity run #50606554848 produced full-resolution previews and clean finite mesh bounds, but the visual-quality gate rejected high-frequency speckle. The renders still showed a dark horizon band and visible seams.
- Root-cause review found the regional preview mixed a Blender FBX center tile with Unity Burst neighbor tiles, while the actual streamer uses Burst meshes for every tile and averages shared-edge normals. The preview is being aligned to the all-Burst runtime path, with Blender FBX retained as an independent import/extent check.
- The runtime streamer was still at verticalScale=1 while the preview used 4x. Align the real runtime with a configurable 4x default and the same oblique camera pitch.
- Replace generic 3x3 high-pass sharpening with a summit/basin gate: only local extrema in genuinely rugged, steep terrain are accentuated. Monotonic slopes and rounded hills must remain unchanged.
- Reduce excessive micro-normal/texture strength, brighten the terrain palette, and raise the preview camera pitch to remove the black sky band.
- Add low-poly instanced tree clusters driven by the real forest/mangrove mask. Keep CPU-readable masks, exclude wetlands/shrubland from tree placement, and cap per-tile instances for mobile performance.
- Next verification: seam-height report, Unity render inspection, speckle gate, forest-mask classification tests, and runtime compile.


### Package A, Tree Library: ten distinct procedural 3D tree species (in progress)
- Added a Blender generator for oak, birch, spruce, pine, cherry, acacia, maple, poplar, willow and palm. Models use actual mesh geometry for trunks, branching, foliage masses, leaf blades/needles and palm fronds; each species has separate bark and foliage materials.
- Added headless Blender build, PNG inspection render, native .blend save, GLB export and GLB round-trip assertions to the Blender geometry workflow.
- This work is not counted as complete until the workflow produces the artifacts and the rendered contact sheet is visually inspected. If the render exposes weak silhouettes, bad proportions, flat foliage, material errors or export issues, revise the generator and rerun.


### Graphics/vegetation verification follow-up (2026-12-20)
- Run #50609614145 generated the regional NOAA terrain successfully. The graphics toolchain smoke test and all terrain-relief tests passed.
- The job stopped before Blender/Unity rendering because the natural-runtime contract validator still required `LoadImage(bytes, true)`. That assertion contradicted the intentional readable-mask change needed for CPU tree placement. Updated the validator to require `false`.
- Hardened vegetation placement for floating-origin movement: instance matrices are tile-local and transformed at draw time; deterministic jitter/yaw is seeded from mask contents rather than the tile's moving world position.
- Empty/non-forest tiles no longer allocate vegetation meshes/materials. Resources are created lazily only when forest instances are visible.
- Added an EditMode test proving forest pixels generate instances while wetland pixels do not.
- Next: rerun the full regional preview, inspect seam reports and rendered terrain, then visually validate vegetation with real natural-landcover data.


### Tree Library iteration log (2026-12-20)
- Blender headless pipeline now builds, renders, exports and re-imports a ten-species mesh library. Successful run: 50611875079; artifact contains editable .blend, GLB and inspection PNG.
- Seven visual iterations were rendered and inspected. Iterations improved leaf density, branch hierarchy, conifer foliage volume, palm pinnate leaflets, canopy shading and species color balance.
- Visual QA remains **not approved**: the current contact sheet is still too stylized/low-poly for the requested realistic standard. Spruce/pine need more natural needle-bearing branch silhouettes; broadleaf crowns need less geometric massing and more organic branching; willow and poplar need more distinctive species-specific architecture. Do not label this library final or integrate it into gameplay until the next visual review passes.
- User explicitly requested a repeated build-render-inspect-revise loop. Continue iterating on this branch and retain the generated PNG as the review gate; workflow success alone is not visual approval.


### Tree Library visual iteration 8–12 (2026-12-20; still not approved)
- Replaced the previous crown ellipsoids and radial-stick layout with species-specific multi-order branch networks and individually modelled leaf blades. Added curved branch centrelines, denser foliage, procedural bark colour/noise response and a two-row ten-tree inspection composition.
- Iteration 8 workflow initially passed and revealed the intended direction, but its broadleaf crowns were too sparse and its palm fronds read as layered scales.
- Iteration 9 hit a Blender API error: `Vector.distance` is unavailable. Corrected to vector subtraction length; no output from the failed run was counted as a visual lap.
- Iteration 10 successfully rendered all ten trees in two rows and fixed the palm leaflet-length calculation. The palm still looked like a radial umbrella; acacia and willow were sparse, while the conifers remained stylized.
- Iteration 11 improved acacia's flat umbrella canopy, willow/poplar leaf size and bark colour variation. It still did not reach natural photographic realism.
- Iteration 12 changed palm geometry to fewer, longer feathered pinnate fronds. Latest successful run: [50614036218](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50614036218), artifact [17361615426](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50614036218/artifacts/17361615426).
- The current preview has all ten species visible, but the result remains stylized/low-poly: oak/cherry/maple/birch canopies are still too uniform, spruce/pine needle structure is spiky, willow and acacia silhouettes need more natural branching, and palm fronds are still too graphic. The bark response is improved but trunk silhouettes and surface detail remain simple.
- **Visual QA: NOT APPROVED.** Do not integrate into gameplay or label the library final. Continue with a more fundamental botanical architecture/material redesign, not merely more density. The latest artifact is an inspection candidate only.
- Latest source commit before this log: `9eb65dc9e79f8a70513ea38f93b981578fe279dfa7b78df1734e9329e8442062`; branch remains `agent/regional-preview-self-trigger`.


---

## New visual-quality mission (started 2026-12-21)

This section supersedes the old quota interpretation. The A/B/C values above are historical ordinal counters only. The former `/100`, `/~10` targets and any need to fill a round are removed. Continue the next ordinal at A-009 when a genuine visual-improvement lap meets the full lap definition. Instrumentation-only commits do not increment the visual-improvement count.

### Branch and starting point
- Working branch: `agent/visual-baseline-instrumentation`, created directly from `agent/regional-preview-self-trigger` at commit `2e29bf5b4ce76d5e17fa6c3c114aa745ce53333812c1119adde50de75cb919a0`. No changes to `main`.
- Current branch had no new local checkout exposed through the connected GitHub interface; therefore a local `git status` cannot honestly be reported. The remote tree and branch tip were inspected through GitHub.
- At the starting commit, latest global Unity run `50737775211` failed before Unity: `download_forest_management.py` received HTTP 504 from its remote source. Its dependent Unity job was skipped. Earlier attempts `50661547748` and `50636883454` were cancelled during the same natural-data preparation path. This is not an Actions quota failure.
- Runs `50737775224` (regional preview) and `50737775207` (global CPU map) on that commit were skipped by their commit-message conditions; they did not produce render artifacts. The global Unity workflow was the one that failed. Do not count these as completed renders.

### Reference-image observations
- The user-provided archive contained three images: `s9-fe1bf7bb9544a4c0d6fdc1c4543d7f34.jpg` (1600x900), `IMG_cc8ce19c-9e8a-4a8a-a405-06704bf043b0.png` (1920x1080), and `IMG_8b046ca4-9444-4705-a44e-ebf187058c66.webp` (1920x1080). All three were opened and visually inspected.
- Shared natural-scene targets, with UI and man-made objects excluded:
  - First image: a steep rocky/vegetated island coast; bright cyan shallows, pale sandy/foamy shoreline, deeper blue water, dark green vegetation in gullies, broken ridgelines and a strongly oblique view.
  - Second image: dry ochre/tan ridges and eroded hills, sparse green patches, a broad calm turquoise-blue bay, a naturally curved pale beach and sunlit rough surface.
  - Third image: broad blue/teal bay with small rocky islands and headlands, green/dark vegetation in sheltered valleys, earth-toned hills, bright coastal shelves and atmospheric distance.
  - Overall: large landforms remain smooth; detail comes from materials, normals, lighting, water response and vegetation texture. Coastlines are irregular and continuous. The camera is close and oblique, approximately 45-55 degrees rather than a distant vertical view.
- Required visual comparison descriptors: shallow-to-deep turquoise/blue water gradient; pale sand/foam transition; mixed earth/vegetation/rock surfaces with soft transitions; readable valley shadowing without black patches; irregular steep coastal rock; snow only where real elevation/latitude warrants it; soft atmospheric haze at distance; fixed oblique 55-degree camera.
- The archive was available for this session and the images were inspected. The configured GitHub interface in this session only creates UTF-8 text files and cannot transfer the uploaded binary image bytes into the remote repository. Therefore the original images have **not** been copied into `reference/`; a text visual specification is added there instead. This remains an explicit incomplete requirement, not a claim of success.

### Baseline source audit (before structural changes)
- Runtime mesh resolution is driven directly by the decoded data width. A full 1025x1025 tile has 1,050,625 vertices and at most 2,097,152 triangles (two triangles per 1024x1024 quad). Any quad touching a NaN/Infinity height sample is omitted.
- The preview renders a 3x3 neighbourhood when all tiles exist. The theoretical no-NoData ceiling is 9,455,625 vertices and 18,874,368 triangles for that 9-tile preview. This is a calculation from the grid and index-generation code, **not yet a measured scene result**.
- The streamer allows up to 96 resident tiles. At the no-NoData ceiling, that is 100,860,000 vertices and 201,326,592 triangles. This is a worst-case arithmetic projection, **not a measured active scene**.
- With the current vertex attributes (position, normal, UV) and 32-bit indices, the theoretical buffer size is about 58.8 MB per full tile, before managed/native copies, CPU allocator overhead, textures and driver allocations. Exact stride/buffer measurements are being added.
- `TerrainTileMeshFactory.Schedule` applies one row-wise Web Mercator vertical correction with `cosh(northing / EarthRadius)`. `BurstHeightTileMeshBuilder` does not apply another Mercator correction. The current `regional-preview.yml` has no runtime `git apply` step. Thus the current tracked path contains one correction, not two; visual continuity is still **unverified** until fresh neighbour-tile renders and edge measurements pass.
- The preview's seam report measures maximum shared-edge height and horizontal-coordinate mismatch before normal averaging. It does not yet measure one-sided edge-gradient continuity or a normalized image-space seam metric.
- Both regional and global renderers create a separate Unity Plane for water. The regional plane is sized from the center tile; the global renderer uses a planet-sized plane. This confirms the structural source of a potential straight water boundary. `WorldWater.shader` samples URP scene depth for seabed depth and computes analytic ripples; moiré behaviour under real GPU sampling is not verified.
- The regional renderer builds all preview tiles through the Burst path; Blender FBX is imported only as an independent centre-tile extent/parity check. The preview is not currently a mixed Blender/Burst surface.
- Regional camera transition currently uses a 55-degree pitch, 48-degree FOV, zoom 0.70-1.00 and 61 frames at 960x540. Its capture region is Alps; it is not yet a coastal reference-matched transition. The global capture renderer makes four oblique world views plus a full-world orthographic view, not three fixed near/medium/far shots.
- The global renderer disables directional-light shadows (`LightShadows.None`). No active SSAO renderer feature, lightmap, light probe or fog setup has yet been proven by a fresh runtime capture. The terrain shader uses slope-driven rock selection and procedural/PBR detail but there is no measured AO contribution.
- The generated project did not contain checked-in `ProjectSettings/ProjectSettings.asset` or `GraphicsSettings.asset` in the inspected branch tree. The current render setup creates URP assets at editor time. Actual project and active Color Space therefore must be read from the Unity Editor at runtime, not inferred from absent serialized settings.
- Height raycast/query API was not verified by the initial focused source search. It remains unmeasured and needs a source-wide audit before any vertex-shader displacement change.
- Dark-area hypotheses remain open: the mesh builder omits quads touching invalid samples; that can create holes, but it does not by itself prove the large dark regions are NoData. Terrain data, normals, shadowing and material output must be sampled independently.
- Prior successful graphics run `50597425624` is evidence that the Unity/Blender/toolchain can run end-to-end, but the recorded visual review found rectangular tile/overlap lines, terrain-water gaps in Greece/Caucasus and a dark empty upper band. Its transition measurements are historical evidence, not the new three-distance baseline.

### Provisional mobile budget (must be checked on a real Android device)
These are engineering guardrails for the next tests, not measured performance claims:
- Target 60 FPS: no more than 1.0 million visible terrain triangles resident in the normal scene.
- Fallback 30 FPS ceiling: 2.0 million visible terrain triangles.
- Optional 120 FPS mode: 0.5 million visible terrain triangles or lower.
- Resident terrain vertex/index buffers: target at or below 64 MiB; terrain PBR/natural-mask textures: target at or below 256 MiB, with platform compression and streaming.
- Main-thread mesh activation/upload target: no more than 8 ms per tile; avoid activating multiple costly tiles in one frame.
- Managed allocation target during steady-state tile swaps: no recurring per-frame allocations; aim below 256 KiB per tile activation. Measure rather than assume.
- The 60/30/120 FPS goals cannot be validated on llvmpipe CI. CI can validate geometry counts, memory estimates, deterministic checksums, Unity compile/import and output integrity.

### Fixed camera comparison points
All A/B comparison renders use the same Greece/Aegean center tile (38.2 N, 23.0 E), 1600x900, yaw 0 degrees, pitch 55 degrees and FOV 48 degrees:
- Near: local orthographic half-height = 0.16 x tile width.
- Medium: local orthographic half-height = 0.30 x tile width.
- Far: local orthographic half-height = 0.50 x tile width.
The camera CSV records the resulting positions and half-heights. Keep the transition capture settings unchanged for A/B comparisons unless a documented experiment is explicitly testing the camera transition.

### Stage exit status
| Stage | Status | Exit requirement still outstanding |
|---|---|---|
| 1. Baseline | In progress | Fresh three-distance Unity renders, baseline transition video, actual scene counts, per-tile timing/GC/buffer sizes, runtime Color Space and height-query audit |
| 2. Geometry and triangle budget | Not started | All zooms within budget; A/B confirms no unacceptable visual regression |
| 3. Tile seams and Mercator | Not started | Height/gradient edge metrics and no visible seams at all fixed cameras |
| 4. Dark areas and NaN | Not started | Attribute each dark region to source samples, omitted faces, normals, shadows or materials |
| 5. Water | Not started | Remove square plane edge; depth/shore gradient; FFT moiré check |
| 6. Lighting and surface | Not started | AO/shadow, fog, material blending, slope rock, detail filtering and histogram gates |
| 7. Tile swaps and 2D/3D transition | Not started | Transition has no spikes/jumps; explain/fix historical ~1.4 s bump |
| 8. Fine detail/vegetation | Deferred pending budget | Only proceed if triangle, memory and FPS budgets allow |
| 9. Full regression audit | Not started; must be penultimate | No untriaged regressions, failed runs or visual artefacts |
| 10. Final repeatability and delivery | Not started; must be last | Two consecutive identical successful outputs, validated downloads, and APK smoke test if available |

### New mission round 1: baseline instrumentation (not yet counted)
- Created isolated branch `agent/visual-baseline-instrumentation` from the specified working branch.
- Added per-tile mesh build time, exact vertex/index counts, GC allocated bytes on the building thread, GC heap delta, Unity allocated-memory delta, mesh vertex/index-buffer estimate, and GC collection deltas to the regional Unity renderer.
- Added exact scene vertex/triangle/buffer totals for each rendered region.
- Added fixed near/medium/far Aegean camera captures at the same geographic focus and view angle; added them to the image-quality validation inputs.
- Added runtime Color Space, quality level, lightmap/probe presence, fog and ambient-mode reporting. These values are pending Unity execution; they are not yet known.
- Added the visual target text under `reference/`. Original reference image binaries remain unavailable for remote commit through this session's text-only GitHub file API, as explained above.
- Next required action for this round: commit and run `regional-preview.yml` with the `[graphics]` condition, inspect every image and the transition artifact, read logs/metrics, then record measured results here. Do not increment A/B/C counters until the full lap definition is satisfied.


### Global-data pipeline root-cause fix (2026-12-21)
- Inspected the failing global Unity run `50737775211` logs. The failure occurred in `get_record_file()` while requesting Zenodo record metadata (`https://zenodo.org/api/records/20396072`), which returned HTTP 504. The TIFF download had not started; therefore the existing 8-attempt resumable file-download loop did not handle this failure.
- Added a bounded retry policy to the metadata request: up to five attempts, timeout 120 seconds, retry only transient HTTP statuses (408, 425, 429, 500, 502, 503, 504) and transient URL/time-out/JSON errors, with capped exponential backoff. Permanent HTTP errors still fail immediately.
- Added a unit test simulating HTTP 504 followed by a valid Zenodo record response. This change is not yet executed in CI.
- This removes the observed single-request failure mode, but it does not guarantee Zenodo availability or prove the 2.1 GB raster download completes. A later global run must validate the source fetch, checksum, and natural-mask production before the global Unity job can start.
- This is a pipeline reliability fix, not a visual-quality lap; ordinal counters remain unchanged.


### CI validation trigger correction (2026-12-21)
- The repository's main `ci.yml` ran only for pushes to `main`, pull requests targeting `main`, or manual dispatch. It therefore did not automatically validate maintenance/test commits on the active agent branch.
- Extended only the push branch filter to include `agent/**`. This makes geodata unit tests and project validation run on the working branch without merging to `main`. Its optional data/APK jobs remain protected by their existing commit-message/input conditions.
- This is a test-coverage / workflow-routing change, not a visual-quality lap. Verification is pending the first agent-branch CI run.


### CI dependency root-cause fix (2026-12-21)
- The first agent-branch CI run `50738796894` successfully executed all 108 geodata unit/integration tests, validated the terrain manifest, and validated the Unity project structure.
- Its natural-only test suite failed at import time because `Tools/ci/tests/test_validate_render_image.py` imports `PIL.Image`, while `ci.yml` installed only `Tools/geodata/requirements.txt` and Pillow was absent. This was an existing CI environment omission, not a failed terrain/content assertion.
- Added Pillow to the shared Python requirements file so CI, render validation and preview workflows install the same image-analysis dependency. The correction is pending a repeated CI run.
- No visual lap counter changes for this build infrastructure fix.
