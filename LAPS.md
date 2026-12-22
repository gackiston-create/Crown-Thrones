# REGNARIS Development Laps

Branch: `agent/victoria-visual-quality`
Scope: repository, terrain data pipeline, mesh geometry, camera, shaders, rendering and delivery.

## Counters (reset for the 2026-12-20 visual-quality mission)

- New mission laps completed: **0 / 60**
- Lap numbering is sequential only. The previous A/B/C quota counters are obsolete and are not targets.
- GitHub Actions quota is not treated as a blocker for this public repository; avoid wasteful runs, but do not stop useful work because of the old counters.


## Provisional mobile rendering budget (must be measured on devices later)

| Profile | Total scene triangles | Resident mesh memory | Resident terrain textures | Total map-resident budget | Frame target |
|---|---:|---:|---:|---:|---|
| Low | ≤300,000 | ≤32 MB | ≤64 MB | ≤128 MB | 30 FPS minimum |
| Balanced | ≤800,000 | ≤64 MB | ≤128 MB | ≤192 MB | 60 FPS |
| High | ≤1,500,000 | ≤96 MB | ≤160 MB | ≤256 MB | 60 FPS; 120 FPS optional on premium devices |

- Tile-build target: ≤50 ms worker time per patch, ≤2 ms main-thread commit; never block a frame for a full tile. Stage/commit at most two new patches per frame and pool mesh resources.
- These are provisional engineering budgets, not measured device capabilities. Final validation requires at least one low-end Android phone and one mid/high-end Android phone. If a candidate exceeds a budget, reduce patch count/resolution or revert it.
- A 129×129 patch is 32,768 triangles and about 0.88 MiB of final position/normal/UV/index buffers. Twenty-four such patches are about 786,432 triangles and 21.1 MiB. This is the working patch target, not a decision to use 129×129 over an entire z6 tile: z6 tiles span 626 km, so the final architecture must subdivide parent RGHT tiles into smaller virtual patches to retain the source's ~600 m sample spacing near the camera.
- A 257×257 patch is 131,072 triangles and about 3.69 MiB. Nine patches are about 1.18M triangles and 33.2 MiB, a possible High-profile far/mid option; 24 patches exceed the triangle budget.

## Stage status for the 2026-12-20 mission

1. **Baseline measurement:** partially complete. A nine-tile Greece scene has measured vertices, triangles, mesh memory and per-tile schedule/complete times. The complete transition MP4, verified GC allocation and all-zoom resident counts are still pending.
2. **Geometry and mobile budget:** not started. Measured baseline exceeds the provisional High triangle and memory budgets by a wide margin. Candidate architecture: adaptive mesh patches/subtiles with a fixed lower mesh grid and full-resolution source height data retained for detail.
3. **Tile seams and Mercator:** root cause identified in raw RGHT vertical shared-edge samples (up to 24.9166 m before vertical exaggeration). Deterministic edge harmonization and north/south tests have been added to the generator; Unity re-render verification is pending.
4. **Dark/flat regions and NoData:** pending. Must inspect RGHT sample validity and mesh triangle coverage.
5. **Water:** pending. Current depth-buffer water shows a checker pattern and lacks the target turquoise-to-deep-blue gradient and beach foam.
6. **Lighting and surface materials:** partial. Color Space was corrected from Gamma to Linear. Fog is off in the measured CI scene; snow, sand, slope-rock transitions and soft ambient occlusion remain pending.
7. **Tile replacement and 2D-to-3D transition:** partial. The 1.4-second interval shows no isolated SSIM/optical-flow spike in the partial capture; camera pitch and projection blend still need A/B tests. Full MP4 validation is pending.
8. **Fine vegetation:** deferred until the geometry/texture budget is stable; no vegetation change accepted.
9. **Full regression and bug review:** pending.
10. **Final render/video and two-run stability:** pending.

The supplied screenshot archive was opened and visually inspected. reference/README.md records the visual target and source hashes, but the original binary screenshots have not yet been committed into reference/; this limitation is explicit.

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
- These are recovery/debugging changes, not a completed visual-improvement lap. Legacy A/B/C counters are obsolete; they have no quota and no completion target.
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


## New mission: Victoria 3 visual target (started 2026-12-20)

### Reference image inspection
- User supplied `Renders.zip` with three screenshots (1920x1080 WebP, 1600x900 JPEG, 1920x1080 PNG). All three were extracted and visually inspected in the current work environment.
- Visual target: oblique close-to-medium terrain view, roughly 45-degree camera pitch; turquoise shallow water grading to deeper blue; bright pale seabed/surf at shore; irregular rocky coastal cliffs and small coves; smooth rounded terrain forms with layered grass/soil/rock textures; fine surface breakup from materials, normals and lighting rather than dense polygon noise; snow on high summits where geographically appropriate; soft distant atmospheric haze and directional valley shading.
- Ignore UI panels, icons, labels, roads, ports, cities, farms and all other human-made structures. No game assets or textures are to be copied.
- Three repeatable camera anchors to standardize next renders: FAR = 45-degree pitch, broad regional landmass with coast; MID = 45-degree pitch, coast + rolling hills + inland relief; NEAR = 45-degree pitch, coastal cliff/cove + surface detail. Exact world coordinates, yaw, distance/FOV and framing must be defined in the capture script and recorded with the first baseline render before comparisons.
- Reference images are present in the session workspace under `/mnt/data/reference/`; **repository tracking of the binary reference images is not yet verified**. Do not claim they are committed until the branch tree confirms it.

### Stage status (new mission; do not inherit old completion claims)
| Stage | Status | Exit evidence |
|---|---|---|
| 1. Baseline measurements | NOT MET | Need same-commit Unity renders at FAR/MID/NEAR, transition video, total scene triangles/vertices per zoom, tile build time, GC, mesh/texture memory, Color Space, raycast and render settings. Existing old screenshots/video are not equivalent to the required fixed anchors. |
| 2. Geometry and mobile budgets | NOT STARTED | No measured per-zoom scene budgets or accepted A/B structural candidate yet. |
| 3. Tile seams and Mercator | NOT STARTED | Need quantitative edge-height/normal/color discontinuity metrics and visual confirmation at all anchors. |
| 4. Dark/NoData regions | NOT STARTED | Cause must be classified per region from source samples, normals and render evidence. |
| 5. Water | NOT STARTED | Need shore continuity, depth gradient, seabed/foam, and FFT-based moire checks. |
| 6. Lighting and materials | NOT STARTED | Need measured histogram plus visual checks for soft AO/shadows, fog, slope-based rock, blended surfaces and detail. |
| 7. Streaming and 2D-to-3D transition | NOT STARTED | Need clean 61-frame video, optical-flow/SSIM/timing evidence and explanation of the 1.4s bulge. |
| 8. Fine detail / vegetation | NOT STARTED | Conditional on measured mobile budgets; may be explicitly rejected if over budget. |
| 9. Full regression review | NOT STARTED | Must be last two stages and cover all prior changes. |
| 10. Final render/video repeatability | NOT STARTED | Must pass two consecutive stable final runs; APK test if license workflow works. |

### First inspection facts
- The remote branch at mission start was `agent/regional-preview-self-trigger`, head `2e29bf5b4ce76d5e17fa6c3c114aa745ce53333812c1119adde50de75cb919a0`. Work is being isolated on `agent/victoria-visual-quality`; do not modify `main`.
- Existing LAPS documents extensive prior experiments, but the latest recorded Unity visuals were not accepted: visible tile boundaries/overlap, terrain-water gaps, dark upper band, and a transition that only partially recovered terrain framing. These are historical observations, not proof of the current branch output.
- Existing regional workflow captures three named geographic areas, but its camera anchors are not yet documented as FAR/MID/NEAR. It must be inspected and likely extended rather than assuming it already satisfies the new baseline.
- Existing global Unity workflow run [50636883454](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50636883454) was active at inspection. Natural-mask generation had reached global tile generation after all source-download steps completed. Its result is not yet known and is not counted as a mission lap.
- A local working-tree `git status` is unavailable in this session because there is no persistent local checkout; remote branch/tree and commit state are the authoritative status. Do not claim local status was clean.
- No mission lap has been counted yet.


### Mission Lap 001 (baseline instrumentation; awaiting Unity verification)
- Primary goal: establish repeatable evidence before changing the terrain representation.
- Added three deterministic camera anchors to each regional capture: FAR/MID/NEAR at 45-degree pitch and 32-degree yaw, with orthographic half-heights fixed at 0.62/0.30/0.12 of the zoom-6 tile width. The same anchor coordinates and camera parameters are reused for every later A/B run.
- Added per-tile CSV measurements: RGHT source resolution, generated vertices/triangles, synchronous schedule time (Mercator correction + allocation), completion time (Burst job + managed conversion + Mesh upload + normals), Unity-reported mesh memory, managed bytes allocated on the current thread, GC heap delta and source height-buffer size.
- Added per-scene geometry totals (vertices, triangles and Unity-reported mesh memory) and render-environment diagnostics.
- The CI Editor setup now records the original Unity Color Space and forces Linear when it was not already Linear. This is a deliberate correction, not a measured statement about a physical phone.
- Regional workflow now requires all nine fixed-anchor PNGs, all per-tile/scene metric reports, and runs image integrity heuristics over the anchor set.
- **Not counted yet:** this lap is only complete after Unity compiles, the regional workflow finishes, the three FAR/MID/NEAR images are opened, and the CSV/scene metrics are checked. Local Unity compilation is unavailable in this session.
- Camera anchor framing uses the Greece/Aegean and other existing regions as repeatable geographic centers. The screenshots will be visually compared to the supplied references, but the references are not content assets to be copied into the game.


### Structural cost audit (source-derived estimate; runtime measurement pending)
- A 1025×1025 tile has 1,050,625 vertices and a full grid has 2,097,152 triangles (6,291,456 indices). The current builder stores position (12 B), normal (12 B), UV (8 B) and 32-bit indices (4 B/index): approximately **58.8 MB per tile** for those mesh buffers alone, before Unity overhead, staging copies, CPU build arrays and textures. This is an analytical lower-bound estimate, not a Profiler measurement.
- Current resident caps of 15/16/24 imply approximately **31.5/33.6/50.3 million triangles** and about **0.88/0.94/1.41 GB** of mesh buffers alone. During LOD replacement, old resident tiles and newly staged tiles coexist until the new set is committed, so peak memory can be higher. These figures explain why mobile geometry reduction is a priority, but structural changes remain gated on the measured baseline and A/B visual comparison.
- `BurstHeightTileMeshBuilder.Complete()` currently allocates managed position and UV arrays, a `List<int>` for all triangle indices and a second index array via `ToArray()`, then uploads vertices/UV/triangles and calls `RecalculateNormals()` on the main thread. The Burst job only fills vertex positions and UVs.
- Current streaming creates new GameObjects/Meshes and destroys replaced tiles; no reusable Mesh pool was found in the inspected controller path. The current swap retains old tiles until the full new desired set is ready, but does not cross-fade.
- The current regional preview water is still a separate finite Unity Plane, and `WorldWater.shader` samples opaque scene depth for bathymetry. This matches the known source of rectangular edge and software-renderer depth artifacts; no water redesign is accepted yet.
- `RegnarisProjectSetup.ConfigureUrpForMobile()` previously did not explicitly set `PlayerSettings.colorSpace`; the baseline instrumentation now logs the original value and sets Linear before the capture. The actual original value must be taken from the Unity log.
- The project repository does not track `ProjectSettings/ProjectSettings.asset`; only `ProjectVersion.txt` is present. Therefore Color Space, URP effects and quality settings must be recorded from the running Unity Editor rather than inferred from a missing serialized settings file.


### Provisional mobile budgets (must be validated on hardware)
| Tier | Visible terrain triangles | Resident terrain mesh memory | Resident terrain texture memory | Frame-rate target |
|---|---:|---:|---:|---|
| Low | ≤300,000 | ≤48 MB | ≤64 MB | 30 FPS minimum, 60 preferred |
| Balanced | ≤750,000 | ≤96 MB | ≤128 MB | 60 FPS |
| High | ≤1,500,000 | ≤160 MB | ≤192 MB | 60 FPS, 120 optional |

- Tile generation must be incremental. No single main-thread tile upload/build step may exceed 4 ms at p95 on the target device; background preparation may take longer, but must not stall rendering. GC allocation target is ≤256 KB per tile upload and ≤256 KB per frame during steady streaming.
- These are engineering budgets, not measured performance claims. The weakest target phone is not yet identified, so a real device test is required before calling the budget validated. If a candidate exceeds a tier, reduce LOD, tile count, texture resolution or concurrency rather than silently raising the budget.
- At a 129×129 grid, a full tile contains 32,768 triangles; 24 tiles would be 786,432 triangles, within the High budget. A 65×65 grid contains 8,192 triangles; 24 tiles would be 196,608. These are geometry arithmetic only; A/B image tests decide the actual LOD.
- The global ETOPO source downloader enforces a WGS84/EGM2008 global raster and a minimum size of 20,000×10,000 samples. For 60-arc-second data, an equatorial z=4 tile spans 22.5° (~1,350 source intervals), while z=5 spans 11.25° (~675 intervals). Thus a 1025-sample output is approximately source-supported through z=4 and upsampled at z=5; Mercator ground spacing varies with latitude. Exact dimensions and per-tile resampling ratios must be confirmed from the actual downloaded raster metadata before finalizing the zoom cutoff.


### Mission Lap 001 verification attempt 1: compile failure (not counted)
- Workflow: [50661833851](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50661833851). Regional NOAA generation, all CC0 PBR downloads, graphics toolchain smoke tests, terrain-relief unit tests, Blender FBX/GLB generation, mesh validation and OIDN preflight all passed.
- Unity stopped before rendering with one C# compiler error: `RegionalPreviewRender.cs(601,33): TileKey has no member Z`. The real property is `Zoom` (confirmed in `TileKey.cs`). No Unity PNG, camera-anchor image, mesh benchmark or transition video was produced. The step's output artifact list confirms there was no preview image artifact.
- Fixed the property access to `key.Zoom` in commit `ab4b386ad678ecf460f3b9aaf1b6e3fcfbf398d68552c73107f9cff3a736f8d1`. This is a one-line compile repair, not a visual lap. The next regional run must confirm compilation and generate the measurements.
- The older global data run [50636883454](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50636883454) still reports `in_progress` with `updated_at=2026-12-20T14:22:33Z`, despite the current session being hours later. It has shown no status update. The connected GitHub action set exposes no cancel-run operation, so cancellation is **not available from this session**; it remains an unrelated stale run and is not used as evidence.


### Mission Lap 001 verification attempt 2: Unity render stalled (not counted)
- Workflow [50663576551](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50663576551) completed regional terrain generation and all pre-render steps successfully. The Unity screenshot step remained `in_progress` with no run `updated_at` change after 18:33:23Z for more than 15 minutes; no logs or images were available from the active job.
- The regional workflow defines `concurrency: regional-preview-${github.ref}` with `cancel-in-progress: true`. A fresh tagged push is used to cancel this stalled attempt through the workflow's existing concurrency rule and retry the same baseline capture. No visual result or measurements are claimed from this attempt.


### Mission Lap 001 baseline evidence recovered from cancelled run
- Run [50663576551](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50663576551) compiled and successfully rendered the first region before the 15-minute no-update rule cancelled the remaining regional captures. The run is marked cancelled, but its already-uploaded artifacts were downloaded and inspected. Three FAR/MID/NEAR images (1600×900) and all 61 transition PNG frames (960×540) exist for the Alps anchor. These are valid visual observations, but the selected permanent A/B anchor is now the coastal Greece region.
- The Unity log confirms the original Color Space was **Gamma**, then the Editor setup changed it to **Linear**. Other actual CI settings: URP 17, fog **off**, ambient mode **Skybox**, MSAA 2, shadow distance 150; graphics device **OpenGLCore/llvmpipe**, 15,983 MB system memory, 512 MB reported graphics memory, 4 processors. These are CI facts, not phone measurements.
- Alps tile seam diagnostic: **12,300 shared edge samples**, maximum height mismatch **0.001 m**, maximum horizontal mismatch **0.031 m**. This strongly suggests the tested geometric tile positions are continuous; it does not yet prove normal/color continuity or the Greece coast.
- The 61-frame transition sequence is present. Measured frame render time on llvmpipe ranged about **1.918–4.713 seconds** (not a device FPS measurement). Frame-to-frame SSIM ranged **0.340–0.929**; optical-flow p95 reached about **21.63 px**. Around frame 42 (70% progress, zoom 0.935, projection blend 0.872), SSIM was 0.345 and flow p95 19.72 px, similar to neighboring frames 37–46. There is no isolated motion spike at frame 42 in these metrics. The camera pitch is still changing during that interval, from top-down toward 45 degrees; this remains a plausible source of the reported apparent bulge and needs A/B testing.
- Visual inspection of the three Alps anchors: mountain relief is too sharp/spiky for the reference, the surface is largely muted olive/beige, and the FAR image exposes a rectangular water-plane edge plus a strong checker pattern. MID/NEAR have no coast in view, so they cannot validate the target water appearance.
- The run's diagnostic artifact initially contained only the three anchor PNGs; the per-tile CSV and scene memory report were written on the runner but were not included in the artifact. The next workflow revision now uploads the CSV, scene metrics and seam report, and logs per-tile/scene measurements directly.
- The transition artifact contained the raw 61 PNG frames and timing CSV, but the video/metrics/keyframes were not yet produced because the job was cancelled before the analysis step. Stage 1 remains **NOT MET** until the coastal Greece capture supplies mesh time/memory/GC metrics and a validated MP4 transition.
- To avoid repeating three full Unity regions for every A/B run, the fixed camera anchor is now the coastal Greece/Aegean region (38.2°N, 23.0°E). The Unity capture is limited to this one 3×3 tile scene; the three-region Blender geometry preflight remains unchanged. This gives a repeatable coast/terrain/water comparison with lower run time.


### Mission Lap 001 coastal capture attempt: stalled (not counted)
- Workflow [50665543701](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50665543701) successfully generated and validated the coastal regional RGHT dataset. Its Unity render step remained in progress with no run `updated_at` change after 18:52:09Z for more than 15 minutes. A fresh tagged push uses the existing per-branch concurrency group to cancel the stalled attempt and recover its logs/artifacts for diagnosis.
- This attempt is not counted as a completed lap. The next retry must be based on the exact stopping point in the Unity log, not blindly repeat the same run.


### Mission Lap 001 measured baseline (Greece coastal scene; Unity/llvmpipe)
- The Unity capture in [50665543701](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50665543701) produced the three coastal FAR/MID/NEAR images and all geometry/seam reports. The run was cancelled during transition-frame generation at frame 53 of 60; it was **not actually idle**. The earlier cancellation decision used `run.updated_at`, which does not update during a long Unity step, and was premature. Future cancellation requires evidence of no frame/log/artifact progress for 15 minutes, not merely an unchanged run timestamp.
- Scene measurement: **9 tiles, 9,455,625 vertices, 18,874,368 triangles, 529,086,744 bytes of Unity-reported Mesh memory** (about 504.5 MiB). Each tile: 1,050,625 vertices, 2,097,152 triangles, 58,787,416 bytes of Mesh memory (about 56.0 MiB).
- Per tile, on the llvmpipe runner: schedule phase min/median/mean/max **316/469/480/817 ms**; completion phase min/median/mean/max **268/401/374/567 ms**; combined mean **853 ms**, max **1,284 ms**. This is a real measurement on the CI software-renderer runner, not a phone benchmark. It includes a 1025² data copy, Mercator correction, peak/valley enhancement, Burst vertex job, managed conversion, full index construction, Mesh upload and normal recalculation.
- Current 15/16/24 resident tile caps would mean **31,457,280 / 33,554,432 / 50,331,648 triangles** and approximately **0.88 / 0.94 / 1.41 GB** of Mesh memory, before source buffers, staging copies, PBR textures and natural masks. This fails all provisional mobile budgets by a very large margin. Stage 2 is now the primary priority.
- The CSV reports `GC.GetAllocatedBytesForCurrentThread=0` for every tile, which is not credible given the allocations in the source code. The `GC.GetTotalMemory` delta varied from -20.6 MB to +49.2 MB and is not a valid per-tile garbage measurement. GC allocation is **not measured yet**; replace this instrumentation with a supported ProfilerRecorder/manual allocation accounting.
- The current `BurstHeightTileMeshBuilder.Complete()` allocates managed position and UV arrays, a large `List<int>`, then a second index array via `ToArray()`, uploads all of them to the Mesh, and recalculates normals on the main thread. The source-level temporary allocation estimate is roughly 70 MB per tile for managed vertex/UV/index arrays alone, plus 25.2 MB of native working buffers and the 58.8 MB final Mesh; this is an estimate, not a Profiler measurement.
- Greece seam measurement: 12,300 shared edge samples; max height mismatch **124.143 m**, horizontal mismatch **0.004 m**. The raw RGHT files confirm this is already present before Unity: east/west shared edges match to float precision, but the y=24→25 north/south edges differ by up to **24.9166 m** raw (p95 up to 8.664 m in one tile pair). The 4× vertical scale plus Mercator correction amplifies the maximum to 124.143 m. Thus the seam is not caused by Burst vertex generation; it originates in the RGHT tile edge samples or their source resampling. The generator's existing integration test only asserts east/west edges and does not assert north/south continuity. Next fix: deterministic shared-edge reconciliation in the RGHT generator, with tests for both directions and four-tile corners, preserving RGHT v1 format and CRC.
- The scene's measured render settings remain: Linear (corrected from Gamma), fog off, ambient mode Skybox, MSAA 2, shadow distance 150, OpenGLCore/llvmpipe. No real-device FPS is available.
- Greece anchor images show useful coastal geography but the target is not met: water remains dark/flat blue rather than luminous turquoise, no pale beach/foam band, no atmospheric haze or snow treatment, and terrain still has too much sharp relief. The FAR image still shows a water-plane boundary/pattern. No final A/B candidate has been accepted.
- Transition analysis for the partial 54-frame Greece capture: SSIM range **0.424–0.933**, optical-flow p95 max **20.71 px**. Around frame 42, SSIM was **0.669**, flow p95 **17.17 px**, and neighboring frames 38–45 were similarly stable. No isolated discontinuity was measured at the 1.4s point; the projection blend is already 0.872 there. The complete 61-frame video and final transition metrics remain pending.


### Mission Lap 001 baseline completed for the coastal preview (visual gate failed; baseline retained)
- Workflow [50667756693](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50667756693) generated all three 45° camera anchors, the regular perspective image, all 61 transition frames, a validated H.264 MP4, transition keyframes, frame timing, geometry metrics and seam diagnostics. The workflow ended **failure only at the image quality gate**: FAR speckle 0.024 exceeded the 0.020 limit. Perspective, MID and NEAR passed. The failure is retained as a useful water-quality signal, not bypassed.
- Full transition video: [artifact 17383890065](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50667756693/artifacts/17383890065). Format H.264, 960×540, 30 fps, 61 frames, 2.033 s. FFmpeg round-trip SSIM against extracted source frames: mean 0.942, minimum 0.935. No invalid frames, no clipped fraction, minimum coverage 0.957.
- Transition metrics: adjacent-frame SSIM mean 0.569 (min 0.408, max 0.967); optical-flow mean 5.00 px/frame, mean p95 12.97 px, max mean 8.42 px, max acceleration 0.871 px/frame²; LPIPS mean 0.00924, max 0.01963. At frame 42 (70% progress, zoom 0.9352, projection blend 0.87195), frame render took 2.726 s on llvmpipe. No isolated discontinuity was measured at the 1.4 s point. Camera pitch at that moment is about 50.7° and is still changing toward 45°.
- Transition render time: mean 3,014 ms/frame, p95 3,729 ms/frame, about 0.34 rendered frames/s on the CI software renderer. This is not mobile FPS.
- Water FFT spot-check over blue-water pixels: the near view has a strong periodic spectral peak (largest peak ≈3.2% of masked spectral power); water luminance standard deviation was only 2.45–4.60. The diagonal wave/checker pattern is visible in the FAR/MID/NEAR images and in the transition. The FAR image also trips the image speckle gate (0.024 > 0.020). This is a genuine water-rendering defect, not a validator threshold issue.
- Current regional manifest tile counts around the Greece center (one 3×3 desired neighborhood, all source tiles 1025²) are z0=1, z1=1, z2=1, z3=4, z4=6, z5=9, z6=9. At 2,097,152 triangles and 58,787,416 bytes per tile, those scenes contain respectively 2.10M/58.8MB, 2.10M/58.8MB, 2.10M/58.8MB, 8.39M/235MB, 12.58M/353MB, 18.87M/529MB and 18.87M/529MB. This is for the generated regional preview manifest, not the empty global manifest.
- Height raycast status: no `Raycast` or `MeshCollider` implementation was found in the repository search. A CPU height sampler is not present and remains unmeasured/not implemented.
- Stage 1 is now **partially met**: the repeatable coastal anchors, mesh counts, per-tile build time, mesh memory, Color Space, CI graphics device, and a complete transition MP4 are recorded. GC allocation remains unmeasured because the current thread-allocation API returned zero; raycast is not implemented; all-zoom runtime counts are inferred from the regional manifest, not a live runtime capture. Do not mark Stage 1 fully complete until those gaps are either measured or explicitly accepted as unavailable.


### Mission Lap 002 planned: RGHT shared-edge continuity
- Main objective: remove the measured 13–25 m north/south RGHT edge discontinuity before changing mesh geometry. The generator now averages both sides of each shared edge, fades corrections two samples inward, preserves NaN semantics, rewrites RGHT v1 with fresh CRC/SHA, and updates manifest min/max/checksums.
- Added a four-tile corner test and a north/south integration assertion; the previous generator test covered only east/west edges.
- Acceptance: generator unit tests pass; the actual Greece 3×3 Unity seam report falls from 124.143 m to ≤0.01 m; camera images show no vertical step at the same seam. Visual comparison uses the same fixed Greece anchors and 61-frame transition.
- This lap is pending CI verification; it is not counted until the new render and seam report are inspected.


### Mission Lap 003 candidates prepared (not yet verified)
- Added a persistent Unity Editor color-space initializer that changes Gamma to Linear on Editor load, rather than relying only on the preview renderer's temporary assignment. It must still be verified in the next Unity compile/build log.
- Added a feature-flagged bathymetric water shader/material. The preview flag is enabled; runtime controller flag defaults off for rollback. The water renderer reuses each terrain tile's existing mesh, clamps its water pass to sea level, clips land using the interpolated RGHT elevation, and derives depth color/shore foam from that same elevation. It does not sample Scene Depth and does not create a finite plane. The old plane path remains available as the A/B fallback.
- Acceptance requires a clean Unity shader compile, no water FFT periodic peak/checker pattern, no rectangular water edge, a turquoise-to-deep-blue gradient, and a visible pale shoreline/foam band. No visual improvement is claimed until the next render is opened and measured.


### Mission Lap 003: verified cost baseline and A/B candidates (2026-12-20)
- The Unity capture in [run 50669747037](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50669747037) completed rendering and produced all FAR/MID/NEAR images, the perspective image, all 61 transition frames and a valid H.264 transition artifact. The run's head was `d1aa1c5287b3a5046b3adc181197cb797a63cc6c06ccd8b1af9c0a059e843db6`; it predates the later Linear initializer and bathymetric-water commits. Therefore it is baseline evidence, not validation of those new changes.
- The diagnostics artifact was downloaded and inspected. Three images show a usable but overly rugged/olive terrain surface. The sea has a visible periodic/checker-like pattern and is still the old plane/Scene Depth path. FAR image failed only the speckle metric (0.024 vs ≤0.020); MID, NEAR and perspective passed. The transition MP4 was successfully generated and uploaded as artifact 17384745757 (49,185,329 bytes).
- Exact scene baseline from the Unity report: 9 tiles, 9,455,625 vertices, 18,874,368 triangles, 529,086,744 bytes of Unity Mesh memory (~504.5 MiB). Each 1025² tile: 2,097,152 triangles, 58,787,416 bytes. Per-tile schedule phase 302–655 ms; completion 277–591 ms. Current-thread GC allocation reports zero, which conflicts with the code's managed arrays/List/ToArray allocations; treat this counter as invalid. Scene memory/time values are real llvmpipe CI measurements, not phone benchmarks.
- Tile seam report now reads 12,300 shared edge samples, maximum height mismatch 0.000 m and horizontal mismatch 0.004 m. This verifies the RGHT edge-reconciliation change in the generated regional data and Unity preview.
- Stage 2 baseline conclusively fails every provisional mobile geometry budget by a wide margin. Do not retain 1025² runtime meshes as the mobile representation.
- Candidate for the next A/B run: retain the full RGHT 1025² source data, Mercator correction and relief enhancement, but deterministically resample only the final mesh vertex grid to 257². Endpoints are preserved and all adjacent preview tiles use the same output resolution, so shared edge sample positions remain aligned. Expected geometry: 131,072 triangles/tile; 1,179,648 triangles for the 9-tile preview. This is a calculation, not yet measured. It retains all source samples for data fidelity and allows a later GPU normal/detail-texture path; it does not claim that 257 vertices preserve all 600 m terrain geometry.
- This candidate is an A/B preview only until its images, seam report, mesh bytes and build times are inspected. Runtime defaults remain unchanged until the A/B is accepted.
- The new bathymetric water path and persistent Linear initializer are also newer than run 50669747037 and remain unverified. The next Unity run must compile/render the exact current branch head before either is considered accepted.


### Reference images visually inspected (received in this session)
- Three original Victoria 3 screenshots are present under `reference/` and were each opened, not just inferred from the ZIP/contact sheet.
- Water: luminous cyan/turquoise in shallow bays, gradually shifting to saturated blue offshore; narrow white/silver wave highlights and a pale foamy shoreline. The surface has fine irregular ripples, not a regular checker/diagonal grid.
- Coast: natural irregular coves and small islands; pale sand or shallow seabed at the waterline, darker exposed rock/cliffs on steeper headlands, no straight rectangular water boundary.
- Terrain: rolling and rounded macro-relief with fine rocky/soil texture; layered grass, scrub and sparse vegetation variation; dry tan/ochre land blends into olive green where vegetation is denser. Rocky slopes are local and follow steepness rather than covering all high ground.
- Lighting/depth: directional sunlight with soft but readable slope shading, ambient fill, subtle distant atmospheric haze. The reference does not use extremely sharp alpine spikes everywhere.
- Camera: elevated oblique perspective, approximately 40–50° pitch, close enough to read coast coves and terrain texture; camera anchors remain FAR/MID/NEAR at the same fixed Greece region for repeatable comparisons.
- UI, labels, roads, ports, buildings, farms and other human-made content are excluded from the target. No game assets or textures are copied; only the visual characteristics above guide original CC0/procedural materials.


### Mission Lap 004: 257-grid A/B render inspected (2026-12-21)
- The current render was generated by workflow run [50675949546](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50675949546), commit `1e18c90dc08eee42bb077f46755a23af5b2d6e223c92ee60861c7242df6e5f09`. Unity rendered successfully; the overall job failed later in transition-video validation, not in C# compilation or image capture.
- I downloaded and opened all four Unity PNGs and all five transition keyframes. The 257x257 mesh A/B result is visibly less dense in geometry, while the land still has the expected large-scale Greek/Aegean relief. The sea still shows a clearly unacceptable regular cyan/white checker shimmer at all camera distances. It is not accepted as final quality.
- New scene measurements: 9 tiles, 594,441 vertices, 1,179,648 triangles, 33,192,216 bytes mesh memory (~31.6 MiB). Compared with the 1025-grid baseline this is a 93.75% triangle reduction and a 93.72% mesh-memory reduction. Each tile has 66,049 vertices, 131,072 triangles, 3,688,024 bytes.
- Tile build timing from CI: schedule phase 351–810 ms; completion phase 19–48 ms per tile. The schedule phase includes synchronous correction/enhancement/resampling and NativeArray setup; these timings are not phone performance measurements. The zero managed-allocation counter is inconsistent with the known managed arrays and List/ToArray allocations, so it remains explicitly invalid. GC heap delta is noisy and not a reliable per-tile allocation measure.
- Color space is confirmed Linear. Fog is disabled in this preview, ambient mode is Skybox, anti-aliasing is 2, shadow distance is 150. Fog and AO remain to be tested.
- Seam check passed for this run: 3,084 shared edge samples; max height mismatch 0.000 m; max horizontal mismatch 0.004 m. This is strong evidence that the tested regional RGHT mesh edges align.
- The transition MP4 is a valid H.264 file, 960x540, 30 fps, 61 frames, 2.033 s. The validator rejected the CRF 18 round-trip because minimum SSIM was 0.8913 against 0.90. This is a codec-fidelity threshold failure, not a Unity render failure. The transition keyframes show no obvious geometry pop in the sampled 0/25/50/75/100% images, but a dark triangular screen wedge is present at the start frame and needs investigation before Stage 7 can pass.
- Root cause candidate for the sea checker is high-frequency wave/specular response: shader defaults had wave spatial scale 0.0012, wave normal strength 0.12 and glint strength 0.32 with a sharp exponent 64. The next A/B lowers these to 0.00022, 0.055, 0.10 and exponent 40. This is a controlled shader-only change; it is not yet verified.
- The next transition encode uses CRF 16 (still H.264 yuv420p for mobile compatibility) and now reports decoded-frame SSIM. This should improve codec fidelity without relaxing the 0.90 threshold.
- Provisional mobile budgets for the next comparisons: <=1.5 million triangles and <=128 MiB resident terrain meshes for the 9-tile visible window; <=16 ms main-thread tile activation/upload target; 60 FPS target, 30 FPS fallback, 120 FPS optional on capable devices. These are engineering targets, not verified device results. The 257-grid result passes the first two geometry/memory budgets, but tile scheduling/completion currently misses the activation-time target and must be improved before acceptance.
- Stage status: Stage 1 baseline is measured and recorded (CI-only timing caveats remain); Stage 2 has a promising 257-grid candidate that passes provisional geometry/memory budgets but is not accepted until visual A/B and runtime activation costs are addressed; Stage 3 seam criterion passes on the tested region; Stage 4 NoData dark-patch cause still needs targeted diagnosis; Stage 5 water criterion fails due checker shimmer; Stage 6 lighting/material criterion is partial (Linear confirmed, but fog/AO and material balance not complete); Stage 7 transition criterion is partial (video valid, codec threshold failed and start-frame wedge unresolved); Stage 8 vegetation detail deferred until the terrain/water base is stable; Stages 9 and 10 not started.


### Mission Lap 005: source NoData inspection and runtime water wiring
- Downloaded and integrity-tested the regional RGHT source artifact from run 50675949546, then decoded the actual version-1 compressed float32 payloads using the documented 32-byte header and raw DEFLATE layout.
- All nine zoom-6 tiles used by the rendered Greece/Aegean preview (x=35..37, y=23..25) contain 0 NaN samples. Their valid elevation ranges are non-flat and span roughly -5,035 m to +2,905 m. Therefore the large dark regions in those particular renders are not caused by NoData triangles or flat zero-filled samples. Stage 4 is not passed yet because the visual dark areas still need shader/normal inspection, but the two proposed causes are ruled out for the tested nine tiles.
- The complete 93-tile regional pyramid contains 25,601,621 NaNs (26.20% overall), concentrated in tiles beyond the exact local preview region and consistent with geographic areas outside the downloaded source raster's coverage. Those NoData values are explicitly preserved by RGHT and skipped in triangle generation; they are not silently replaced with invented terrain.
- Found and fixed a runtime integration omission: the bathymetric water material was assigned to the startup scene, but the serialized `useBathymetricWater` switch remained false. The generated runtime scene now explicitly enables it via SerializedObject, and the project contract validator requires that setting. Without this, player builds could continue to use the old finite water plane despite the new shader existing. The editor preview path was already using the new water mesh directly.
- Current regional run for the shader wave A/B, higher-fidelity transition encode, and runtime-water wiring is [50684731373](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50684731373). The previous attempt 50683420112 rendered Unity images, but a newer commit cancelled its later validation/upload steps; it is not treated as a completed evidence run.

- Validation dispatch: all code and diagnostics edits above are committed together; the following regional preview run is the first run intended to validate this complete commit.


### Mission Lap 004: first 257² Unity A/B accepted for geometry; water A/B rejected (2026-12-21)
- Complete Unity regional preview run: [50684801718](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50684801718), conclusion success, branch head `5743a26b...`. It produced all four 1600×900 Unity views and a 61-frame 960×540 H.264 transition.
- The 257×257 mesh A/B is a major geometry reduction: 9 tiles now contain 594,441 vertices and 1,179,648 triangles (from 9,455,625 vertices and 18,874,368 triangles), and Unity-reported mesh memory is 33,192,216 bytes (~31.6 MiB, from ~504.5 MiB). Each tile is 131,072 triangles and 3,688,024 bytes. All 9 tile edges matched in the Unity report: 3,084 samples, 0.000 m maximum height mismatch and 0.004 m horizontal mismatch. This meets the provisional 2-million-triangle / 64-MiB scene geometry budget in CI, but not yet a phone performance guarantee.
- The 257² render looks continuous and more mobile-plausible geometrically; the macro terrain is still over-rugged/olive and lacks convincing fine material detail. Do not claim Victoria 3 visual parity.
- Water A/B is explicitly rejected: the same-mesh bathymetric path removed the rectangular water plane, but the current material still produces an obvious periodic checker/moire pattern in FAR/MID/NEAR images. Visual root cause identified in the material: `_WaveScale=0.0012`, `_WaveStrength=0.12`, `_SpecularStrength=0.32` on projected coordinates measured in metres; the high-frequency specular waves alias at the rendered pixel density. The next A/B lowers these to 0.00008, 0.035 and 0.06. It is not accepted until the new images and water FFT confirm the pattern is gone.
- Transition video is valid and decodes to 61 frames at 960×540 / 30 fps (2.033 s). No invalid frames; coverage ≥0.959; no clipping; optical-flow acceleration max 0.759 px/frame. This supports smooth camera motion in this capture, but it does not yet explain/confirm the previously reported 1.4-second terrain bulge. Adjacent-frame SSIM is not a suitable monotonic smoothness metric for intentional camera motion. CI render time averages 1635 ms/frame on llvmpipe and is not a phone FPS measurement.
- Unity project color space is confirmed Linear in this CI scene. Fog is currently disabled; ambient mode Skybox; AA=2; shadow distance=150. Light probes/lightmaps and mobile AO/fog costs still need explicit evaluation.
- New optimization: mesh resampling now occurs before Mercator correction and relief enhancement, so only the selected 257² output grid is corrected/enhanced while the full-resolution RGHT source remains intact. Expected to reduce per-tile CPU work and temporary arrays substantially; the next run must measure the actual change and check shared seams.
- Stage 1 is partially met: triangle/memory baselines, color space and camera video recorded. Build timings are measured on CI but not representative of a phone; GC allocation counter is inconsistent with managed arrays and remains untrusted. Runtime height raycast implementation is not yet verified.
- Stage 2 geometry budget: met for the 9-tile preview at 257² (1.18M triangles / 31.6 MiB); actual mobile frame-time budget remains unverified.
- Stage 3 seam criterion: met for this regional capture (max height mismatch 0.000 m, horizontal 0.004 m); global multi-zoom coverage still unverified.
- Stage 5 water criterion: not met; old checkerboard is documented and the lower-frequency material A/B is pending.


### Mission Lap 006: water root-cause isolation A/B (2026-12-21)
- Inspected the complete successful regional run [50686789828](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50686789828), including all FAR/MID/NEAR and perspective Unity PNGs, all five transition keyframes, the H.264 MP4, per-tile timing CSV, geometry report, seam report, and Blender geometry previews. ZIP integrity checks passed for all four downloaded artifacts.
- The current Unity water images are improved over the earlier severe checkerboard: the rectangular water plane is absent and the shoreline follows the bathymetric mesh. However, the sea is still mostly a flat bright turquoise, the pale shoreline band is too narrow/irregular at the fixed 257-grid, and a dark periodic-looking patch remains visible in the FAR view and the transition's opening keyframe. Therefore Stage 5 remains not met.
- The previous shader A/B lowered wave parameters in the material to WaveScale=0.00008, WaveStrength=0.035, SpecularStrength=0.06, but the image still did not achieve a reliable depth gradient. The shader code computes depth from the RGHT mesh vertex height and uses a 4200 m depth range; the material values are applied to the bathymetric water renderer. A simple FFT probe of the blue-dominant water crops found strong low-frequency energy but did not yet isolate a stable checker-frequency peak; do not claim the moire root cause is proven.
- Next controlled isolation A/B sets all analytic wave and specular contributions to zero, reduces the depth-color range to 2600 m to make Aegean bathymetry visibly measurable, and widens the foam band to 260 m because the 257-grid's vertex spacing cannot represent a 24–42 m shoreline band consistently. If the dark pattern remains in this no-wave render, the wave shader is not its cause and the next investigation must target mesh interpolation/overlap, depth clipping, or the software rasterizer.
- Scene metrics remain 9 tiles / 594,441 vertices / 1,179,648 triangles / 33,192,216 bytes mesh memory. The nine tiles each use 257² vertices and 131,072 triangles. Per-tile schedule phase is 31–222 ms and completion phase 22–52 ms on llvmpipe; these are CI timings only. GC allocation counter still reads zero despite known managed allocations and is not accepted as a valid GC measurement.
- Seam report: 3,084 samples, 0.000 m maximum height mismatch and 0.004 m horizontal mismatch. Stage 3 passes for this tested region only. Stage 2 geometry and mesh-memory budget pass for the 9-tile window, but no real-device frame-time result exists.
- Transition: 61 H.264 frames, 960×540, 30 fps, 2.033 s; 0 invalid frames; coverage ≥0.959; no clipping; mean optical flow 4.67 px/frame, max mean 7.38 px/frame, max flow acceleration 0.685 px/frame. This run does not conclusively diagnose the reported 1.4 s bulge. Start frame still has a visible dark triangular screen wedge, so Stage 7 remains partial.
- Blender's separate RGHT FBX previews were also opened. They show usable CC0 surface detail but the exported terrain presentation has a strong abrupt relief transition and is not the Unity runtime view; do not use it as evidence that Unity surface texturing is complete.
- Color space remains confirmed Linear. Fog is disabled; AO is not implemented/verified; lighting/material balance is still too olive and macro-rugged relative to the reference. Stage 6 remains partial.
- Stage 1 remains partially met: scene counts, mesh memory, CI tile timings, Linear color space and video are recorded. Runtime height raycast is not implemented; GC allocation is not reliably measured; phone performance and weakest target device are unknown.
- Current phase status: Stage 1 partial; Stage 2 geometry/memory budget passed for the 9-tile capture only; Stage 3 regional seam criterion passed; Stage 4 tested dark patches are not RGHT NaNs and are not flat source data, but their rendering cause remains unresolved; Stage 5 not met; Stage 6 partial; Stage 7 partial; Stage 8 deferred; Stages 9–10 not started. No stage is marked as a five-lap dead end.


### Mission Lap 006: no-wave bathymetry A/B verified (2026-12-21)
- The exact no-wave commit rendered successfully in [run 50727154728](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50727154728). All workflow steps passed, including Unity screenshots, the 61-frame transition encode, render-quality validation, and artifact upload.
- Opened all four 1600×900 Unity images and the five transition keyframes. The dark periodic/checker-like sea patches from the previous A/B are no longer visible as a regular grid. The water now clearly grades from bright turquoise in shallow Aegean water to deep navy in the offshore basins. The rectangular plane edge is absent, and the coast follows the terrain mesh. This is the best water result so far.
- This is not yet a full Stage 5 pass: waves/specular were deliberately disabled for isolation, so visible ripples and reflected glints are not yet present. The foam band is wider and more coherent, but still does not reproduce the delicate pale shoreline seen in the reference. The water FFT was probed on masked image crops, but no validated frequency-domain acceptance threshold exists yet; do not claim a formal FFT pass.
- The no-wave images show the water issue was materially tied to the previous analytic wave/specular treatment or its interaction with the software renderer. This is visual evidence, not proof of the exact shader instruction responsible. Next A/B cautiously restores broad, low-amplitude waves and very weak glints (WaveScale=0.00022, WaveSpeed=0.08, WaveStrength=0.018, SpecularStrength=0.012), preserving the 260 m foam band and 2600 m depth range. If periodic artifacts return, revert to the verified no-wave baseline.
- Current geometry remains 594,441 vertices / 1,179,648 triangles / 33,192,216 bytes mesh memory for the 9-tile preview. Build timing for the 9 tiles: schedule mean 53.9 ms, max 90.5 ms; completion mean 32.9 ms, max 46.5 ms on llvmpipe. These are CI measurements, not phone timings. The 257-grid resampling optimization is still in effect.
- Seam report remains 3,084 samples, maximum height mismatch 0.000 m and horizontal mismatch 0.004 m. Stage 3 passes on this region. Linear color space remains confirmed. Fog remains disabled and terrain still appears too olive/smooth at medium distance; Stage 6 remains partial.
- Transition metrics: 61 frames, 960×540, 30 fps, 2.033 s; 0 invalid frames; coverage ≥0.959; no clipping; adjacent-frame SSIM mean 0.694 (expected to vary with camera motion); optical-flow mean 5.02 px/frame, maximum mean 8.30 px/frame, maximum acceleration 0.694 px/frame; H.264 round-trip SSIM minimum 0.953. The opening keyframe still has a dark triangular uncovered corner at the left edge, so Stage 7 remains partial. No clear 1.4 s bulge was identified by these metrics.
- Stage 5 status is now partial with depth gradient and no rectangular boundary verified; subtle waves/reflections and formal FFT gate remain. Stage 1 partial; Stage 2 geometry/memory budget passed for this regional window only; Stage 3 regional seam passed; Stage 4 unresolved rendering dark-patch diagnosis (not NaN/flat source data in tested tiles); Stage 6 partial; Stage 7 partial; Stage 8 deferred; Stages 9–10 not started.

### Mission Lap 007: restrained water ripple A/B (pending)
- Main objective: add subtle broad ripples and faint specular glints to the accepted no-wave bathymetry baseline without reintroducing periodic/checker artifacts.
- No changes to RGHT, mesh geometry, water depth range, shoreline width, camera anchors, or lighting are included in this lap. Compare the next Unity render against Lap 006 at the exact same FAR/MID/NEAR anchors.


### Mission Lap 007: restrained ripple A/B rejected (2026-12-21)
- Unity run [50729027789](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50729027789) completed successfully and uploaded all expected preview artifacts. This is technical workflow success only, not visual acceptance.
- Opened the three fixed 1600×900 Unity captures (FAR, MID, NEAR). The bright/dark checker pattern is plainly visible across offshore water in all three. Therefore the low-amplitude ripple A/B is rejected. The previous assumption that the no-wave version had removed the pattern is not repeatable in this capture; no causal claim is made yet.
- The material's wave values were restored to zero in the next commit. The image still has good broad bathymetric color separation and no finite rectangular water-plane boundary, but Stage 5 remains failed because of checker artifacts and missing convincing fine wave reflections.
- Important shader observation for the next diagnosis: the bathymetric water shader clips and shades the same terrain mesh using interpolated per-vertex `positionOS.y`, while `_VerticalScale` converts it back to metres. The checker is spatially regular even far offshore, where a smooth depth gradient should dominate. Next inspect the mesh vertex height interpolation, per-tile mesh/index continuity, object transform/scale and render-target sampling before altering water color or adding more wave effects.
- Run artifacts were successfully uploaded: Unity perspective preview artifact ID 17407762741 (64,254,528 bytes), diagnostics 17408376217, and transition video 17408221576. The preview ZIP passed `testzip()`; all four Unity PNGs are 1600×900. The three fixed views were visually inspected. The transition artifact exists but the full video metrics have not yet been re-run for this lap.
- Stage 1 remains partial; Stage 2 remains within the tested nine-tile regional geometry/memory budget only; Stage 3 seam report remains 0.000 m maximum height mismatch / 0.004 m horizontal mismatch for the tested region; Stage 4 unresolved visual dark patches; Stage 5 not met; Stage 6 partial; Stage 7 partial; Stage 8 deferred; Stages 9–10 not started. No five-lap dead end is declared.

### Reference archive and visual target (2026-12-21)
- Received and opened all three images from the user's `Renders.zip` (one 1600×900 JPG, one 1920×1080 PNG and one 1920×1080 WEBP).
- Visual specification: turquoise shallow water grading to deep blue; thin pale coastal foam/sand; smooth macro terrain with green vegetation, tan soil and exposed rock; soft valley/coastal-cliff shadows; subtle distance haze; localized snow on highest peaks; close/medium oblique camera around 45 degrees. Interface, text, icons, cities, ports, roads and farms are excluded.
- Added `reference/README.md` with the visual specification and fixed FAR/MID/NEAR comparison rule. The binary reference images themselves are not yet committed: the available GitHub file-write interface accepts UTF-8 text only, so the image payloads from the mounted archive could not be transferred through that interface. Do not claim the image-copy requirement is complete.
- Old A/B lap quotas are obsolete. Lap counters are sequential only; no 100-lap target or quota remains.

### Mission Lap 008: revert rejected ripple A/B and diagnose offshore checker (in progress)
- Reverted `_WaveScale`, `_WaveSpeed` and `_WaveStrength` to zero in `REGNARIS_BathymetricWater.mat`, restoring the known no-wave baseline. `_SpecularStrength` remains zero. The Unity render must verify this revert.
- Primary objective: prove whether the offshore checker originates in the bathymetric mesh/height interpolation, tile/index pattern, transform precision, or software render path. No further visual parameter tuning until this is isolated.


### Mission Lap 008: baseline restore and render interruption (2026-12-21)
- The pending high-detail NOAA 15-arc-second input run [50731220022](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50731220022) was cancelled during chunk 7 of 21. The first six latitude chunks downloaded, but the tile-pyramid, verification and upload steps were skipped. This is not a data-generation success and does not replace the existing regional input.
- The cancellation occurred while the runner was downloading remote NOAA chunks; the run did not reach Unity rendering. No render conclusion can be drawn from it. A later render run is required after the shader change below.
- Water material values are restored to the zero-wave/no-specular isolation baseline. The purpose is to remove the previously rejected analytic ripple A/B from the comparison.

### Mission Lap 009: remove triangle-interpolation pattern from bathymetry (in progress)
- Root-cause evidence: the water pass used the same 257x257 terrain mesh and interpolated each vertex elevation across the mesh triangles (input.positionOS.y). It then converted that piecewise-linear value directly into water depth and color. This makes the sea-color field inherit the terrain triangulation pattern. The pattern being visible offshore, where bathymetric color should vary smoothly, is consistent with this mechanism. It is a strong code-level cause, not yet a rendered proof.
- Implemented a compact per-tile RFloat height texture sampled in the water fragment shader. The texture is derived from the exact completed mesh vertices, uses bilinear filtering, and is capped at 257x257 (about 264 KiB per tile). Water depth/color now samples this field per fragment rather than interpolating height across each triangle.
- Bound the texture in both the runtime streaming controller and the fixed-camera preview renderer. A small owner component releases each texture when its water tile is destroyed. RGHT input and serialization are untouched.
- Primary acceptance test: same FAR/MID/NEAR cameras and same 2-second transition, compare with the Lap 007 rejected ripple images and the Lap 006 no-wave images. Check whether the offshore checker/triangle grid disappears without losing the turquoise-to-deep-blue gradient or shoreline. Also inspect Unity logs for RFloat texture creation/sampling errors.
- Pending: Unity compile, actual screenshot inspection, FFT threshold and runtime memory check. Do not mark Stage 5 passed until the new capture is opened and inspected.
- Reference specification from the three user-provided images: oblique close/medium camera around 45 degrees; natural coastlines with pale narrow foam/sand; cyan/turquoise shallows grading to blue offshore; subdued but varied green vegetation, ochre soil and exposed rock; soft relief shadows and distance haze; snow limited to the highest peaks. Human-made UI, towns, roads, farms and ports are excluded. The images were opened and inspected. The original binary files are not yet present in the repository because the connected GitHub file writer only accepts UTF-8 content; reference/README.md records the specification. This binary-copy requirement remains incomplete.
- Old A/B quotas are retired. Lap numbering is sequential only; there is no 100-lap target or quota.

### Current stage status after Lap 009 implementation
- Stage 1: partial. CI scene counts, mesh memory, tile timings and Linear color space recorded; runtime Raycast and reliable GC allocation measurement remain unavailable.
- Stage 2: regional nine-tile mesh count/memory are within the provisional budget; global zoom coverage and real-device performance are unverified.
- Stage 3: regional seam comparison passed for the tested region (0.000 m height mismatch, 0.004 m horizontal mismatch); global coverage not verified.
- Stage 4: source data checks rule out NaN and flat source values in the tested dark regions; final rendering cause still unresolved.
- Stage 5: not met; fragment-sampled height texture is implemented but not yet rendered/inspected.
- Stage 6: partial; Linear confirmed, but fog/AO and full surface balance remain incomplete.
- Stage 7: partial; 61-frame transition exists, but opening-frame coverage wedge and the reported 1.4 s bulge are not conclusively resolved.
- Stage 8: deferred pending mobile budget.
- Stages 9–10: not started. No five-lap dead end declared.
- New mission laps counted toward the 60-lap cap: 9 (Lap 009 is in progress).


### Mission Lap 009: fragment-sampled bathymetry A/B accepted (2026-12-21)
- Unity preview run [50731910877](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50731910877) completed successfully. The NOAA ETOPO 15-arc-second regional source was downloaded, converted into RGHT tiles, verified, and uploaded. The Unity job passed C# project contract tests, terrain relief/render gates, Blender geometry validation, Unity screenshot verification, transition encoding, and render-quality validation.
- The old triangle-interpolated bathymetry capture from run 50729027789/artifact 17407762741 was compared against the new texture-sampled capture/artifact 17409571675. Opened FAR/MID/NEAR images from both runs. The strong cyan/white checker pattern that covered the offshore water in all three old views is absent in all three new views. The water now has a smooth turquoise-to-navy depth gradient; the finite rectangular water-plane boundary remains absent. This is visual A/B evidence supporting the code-level diagnosis that fragment interpolation of per-vertex height on the terrain triangles created the checker.
- FFT/high-frequency isolation on the same FAR offshore crop (x=0..500, y=600..900 px): after Gaussian high-pass (sigma 12 px) and Hann-windowed 2D FFT, the largest non-DC spectral peak ratio fell from 25,883,054 to 262,896 (98.45x lower). High-pass luminance RMS fell from 3.455 to 1.673 (51.6% lower). The same crop's mean absolute high-pass residual fell from 2.719 to 0.355 (86.9% lower). This is a targeted diagnostic crop, not a claim that every water pixel is free of all moiré frequencies.
- Same-view image SSIM against the rejected checker capture: FAR 0.8224, MID 0.8673, NEAR 0.9075. The changes are localized mainly to water, while land/camera composition remains highly similar. LPIPS for old-vs-new still images was not computed in this analysis environment; CI's transition validator did compute adjacent-frame LPIPS.
- The new water field is sampled from a compact 257x257 RFloat texture derived from the exact completed mesh vertices. Per-tile texture payload is 264,196 bytes; nine preview tiles add 2,377,764 bytes (~2.27 MiB), and 24 resident tiles would add 6,340,704 bytes (~6.05 MiB), excluding Unity texture-object overhead. Textures are owned by each water child and released on destruction. The runtime controller and Editor preview both bind the texture.
- Fixed anchors: all images are 1600x900, FAR/MID/NEAR pitch 45°, yaw 32°. Automated quality values (first render): FAR coverage 0.9646, speckle 0.00408, banding 0.01340, coherence 0.97477; MID coverage 1.0, speckle 0.00225, banding 0.02868, coherence 0.90144; NEAR coverage 1.0, speckle 0.00065, banding 0.02586, coherence 0.94094. All quality gates returned [ok].
- The preview was repeated on the exact same source commit using the workflow job rerun. Second-run artifacts include 17410835869 (Unity previews), 17410791146 (diagnostics), and 17410069491 (transition). First-vs-second FAR/MID/NEAR image SSIM was 0.999792 / 0.999386 / 0.999060, with mean absolute pixel differences 0.030 / 0.072 / 0.152 on 8-bit RGB. Scene geometry, seam report and render-quality values matched to rounding. This is strong repeatability evidence for this regional capture.
- Geometry remains 9 tiles / 594,441 vertices / 1,179,648 triangles / 33,192,216 bytes mesh memory. The added bathymetry textures bring the nine-tile mesh+height-texture payload to about 35.57 MB, excluding other textures/materials/Unity overhead. The 24-tile theoretical mesh payload is about 88.51 MB plus 6.34 MB bathymetry textures, but 24 full 257-grid tiles would total 3,145,728 triangles and exceed the current High-profile 1.5M triangle budget. Do not infer all-zoom mobile compliance from the nine-tile preview.
- Per-tile timing on first run: schedule mean 65.44 ms / max 168.98 ms; completion mean 40.42 ms / max 90.91 ms. Exact-commit rerun: schedule mean 56.51 ms / max 144.80 ms; completion mean 40.82 ms / max 104.08 ms. These are llvmpipe CI times. The current completion phase is far above the strict 4 ms main-thread commit target; mobile incremental upload/pooling work remains necessary. The GC allocation counter still reports 0 despite heap deltas from about -28 MB to +6.5 MB, so managed allocation is not reliably measured and must not be treated as zero.
- The setup script detected Color Space=Gamma and changed it to Linear; the subsequent diagnostic confirmed Linear. Fog is still off, ambient mode is Skybox, MSAA 2 and shadow distance 150. Graphics device remains OpenGLCore/llvmpipe.
- Transition repeated on both runs: 61 frames, 960x540, 30 fps, 2.033 s; adjacent SSIM mean 0.69454; optical-flow mean 5.013 px/frame, max mean 8.296 px/frame, max acceleration 0.691; adjacent LPIPS mean 0.01157; H.264 round-trip SSIM minimum 0.95461; no invalid frames, minimum coverage 0.95988. Mean Unity capture frame time is 1181.56 ms on llvmpipe and is not a phone FPS result. The opening frame still has a dark triangular uncovered corner at the left edge. Frames around 1.4 s (indices 40-44) were opened; no isolated bulge or abrupt geometry pop is visible there, though the camera continues its intended perspective movement.
- Visual comparison to the Victoria 3 references: water depth separation and coast-following boundary improved substantially, but there is no visible moving wave detail or convincing sun-glint/reflection; the pale surf/foam is weak and uneven. Land remains broad, olive/tan and soft, with little high-frequency CC0 surface detail; there is no atmospheric haze, convincing AO or snowline detail. The map is now a cleaner foundation, not yet at the reference's photorealism.
- Stage 5 status: partial, major checker-pattern cause addressed and targeted FFT evidence supports the improvement; full foam/wave/reflection appearance and a broader all-view FFT gate remain outstanding.
- Stage 1 remains partial; Stage 2 passes only the nine-tile preview arithmetic, not all-zoom/mobile budgets; Stage 3 passes this tested regional seam set (0.000 m height, 0.004 m horizontal); Stage 4 remains unresolved for dark terrain patches; Stage 6 partial; Stage 7 partial due the opening wedge, though no 1.4 s bulge is visible in inspected frames; Stage 8 deferred; Stages 9–10 not started. No five-lap dead end declared.
- New mission laps counted toward the 60-lap cap: 9. Lap 009 is complete. Lap quotas remain removed.

### Mission Lap 010: improve terrain material realism and relief lighting (in progress)
- Primary objective: bring land closer to the supplied Victoria 3 references without changing RGHT data, mesh resolution or the accepted bathymetric texture path.
- Evidence before changes: current captures have broad olive/tan land colors, very smooth surface breakup, no distance haze and no verified AO. CC0 PBR texture assets are downloaded by setup and currently assigned to the terrain material, but their triplanar detail is visually weak at FAR/MID/NEAR.
- Next A/B should isolate the terrain shader/material balance: verify actual imported albedo/normal/roughness textures and their sRGB/linear import flags; inspect texture tiling against world-space tile size; adjust material contribution/scale and add distance haze/soft valley shading only where supported by existing URP settings. Preserve the three fixed camera anchors and accepted water shader.
- Do not add dense mesh geometry or vegetation until the mesh/texture budgets and phone limits are measured. Keep the water shader and mesh geometry unchanged during this land-only A/B.


### Mission Lap 010: CC0 land-detail strength A/B (in progress)
- Baseline evidence from run [50736290664](https://github.com/gackiston-create/Crown-Thrones/actions/runs/50736290664): all three 1600x900 fixed-anchor images pass automated quality gates, but the opened land surface remains broad olive/tan with very weak visible fine texture compared with the reference. Logs confirm both Poly Haven rock maps and ambientCG ground maps are actually assigned (albedo=True, roughness=True, normal=2/2); this is not a missing-asset fallback.
- Current material settings before this A/B: PBR world texture scale 0.0005, PBR blend strength 0.42, normal strength 0.26. The 1K textures are imported with correct color/normal flags, repeat wrapping, trilinear filtering and mipmaps; current max size is 1024 and compression is enabled.
- Candidate A/B changes only land material contribution: world texture scale 0.0005 -> 0.0010, PBR blend strength 0.42 -> 0.62, and normal strength 0.26 -> 0.34 (fallback one-normal value 0.18 -> 0.22). The accepted bathymetric water shader, height texture, mesh grid, lighting, camera and RGHT input are unchanged.
- Acceptance: compare FAR/MID/NEAR at the same camera anchors; verify visible ground/rock texture without repeating obvious patterns, aliasing, washed-out colors or harsh normal noise. Reject/revert if any view looks worse or quality gates fail. Fog/AO are intentionally not part of this A/B and remain separate follow-up work.


## فاز آماده‌سازی (اعمال روی شاخهٔ توسعهٔ نقشه)

این بخش یک فاز زیرساختی مستقل است و در شمار Mission Lapهای نقشه نیست.

- این شاخه از `agent/victoria-visual-quality` منشعب شد تا زیرساخت مشترک به شاخهٔ فعال نقشه هم برسد، بدون ادغام یا بازنویسی کدهای Mission Lap 010.
- فایل `setup.sh` با نسخهٔ پین‌شدهٔ مشترک جایگزین شد؛ `Tools/doctor.sh`، `Tools/ci/blender_doctor.py`، `Tools/requirements/graphics.txt`، `Tools/geodata/requirements.txt` پین‌شده، Composite Action و Workflow دکتر اضافه شدند.
- CI این شاخه برای استفاده از Composite Action و اجرای doctor اصلاح شد؛ regional preview، Blender geometry smoke، global natural renders و هر دو بخش global Unity renders نیز به نصب مشترک وصل شدند.
- Action مسیر `setup.sh` را از `GITHUB_ACTION_PATH` پیدا می‌کند تا در ریشهٔ ریپو یا وقتی پروژه داخل پوشهٔ `project/` استخراج شده است، درست کار کند.
- مشکل Git SHA-256 مخزن با دریافت tarball از GitHub API رفع شد؛ استفاده از checkout گیت روی runnerهای SHA-1 شکست می‌خورد. URL API نیز ثابت شد تا به متغیر محیطی تعریف‌نشده وابسته نباشد.
- این فاز به کد Runtime، صحنه‌ها، Assets یا داده/فرمت RGHT دست نزده است؛ فایل‌های باینری، خروجی‌های تولیدشده و رندرها commit نشده‌اند.
- وضعیت اجرای این شاخه باید از runهای جدید doctor و Blender geometry smoke تأیید شود؛ workflowهای global به‌دلیل زمان و هزینهٔ تولید دادهٔ جهانی marker-gated باقی می‌مانند.
- این فاز جزو Mission Lap 010 نیست؛ پس از تأیید زیرساخت، کار اصلی متریال زمین دقیقاً از A/B ثبت‌شده در Mission Lap 010 ادامه پیدا می‌کند.


### Mission Lap 010: PBR world-frequency A/B (candidate, pending render)
- Previous candidate changed three settings together and only modestly improved the land surface: PBR scale 0.0010, blend 0.62, normal 0.34. Baseline-to-candidate mean absolute image difference was 3.25/255 at MID and 5.18/255 at NEAR; visual improvement is visible but still too subtle.
- This A/B isolates exactly one variable: PBR world texture scale 0.0010 -> 0.0015 (script override and shader default). Blend strength remains 0.62, normal strength remains 0.34; water, lighting, camera, geometry and RGHT data are unchanged.
- Acceptance: stronger visible ground/rock texture at MID/NEAR without aliasing, obvious tiling, speckle, or loss of texture at FAR. If the fade/aliasing gate worsens or the material becomes noisy, reject and return to 0.0010.

- First preview attempt was cancelled when the follow-up LAPS documentation commit superseded its in-progress install. Re-triggering the exact same code A/B from the latest branch head; no material setting changed after the candidate commit.

- Triggered the 0.0015 world-frequency candidate from the current branch head with a `[graphics]` documentation commit so the regional-preview workflow actually runs on the candidate shader/material state. This is an evidence-only trigger; no further material/runtime/RGHT change is included.


### Mission Lap 010: PBR world-frequency A/B (candidate, pending render)
- Previous candidate changed three settings together and only modestly improved the land surface: PBR scale 0.0010, blend 0.62, normal 0.34. Baseline-to-candidate mean absolute image difference was 3.25/255 at MID and 5.18/255 at NEAR; visual improvement is visible but still too subtle.
- This A/B isolates exactly one variable: PBR world texture scale 0.0010 -> 0.0015 (script override and shader default). Blend strength remains 0.62, normal strength remains 0.34; water, lighting, camera, geometry and RGHT data are unchanged.
- Acceptance: stronger visible ground/rock texture at MID/NEAR without aliasing, obvious tiling, speckle, or loss of texture at FAR. If the fade/aliasing gate worsens or the material becomes noisy, reject and return to 0.0010.
- The first preview attempt was cancelled by a superseding documentation commit. The candidate must be rendered from the consolidated branch head before acceptance; no visual acceptance is inferred from code or workflow success alone.


# سطح اول (Level 1) — بنیاد جهانی داده و Terrain

## نقطه شروع ممیزی از main
- شاخه مبنا: `main`، commit `5f8449b071742a1d31490b84b25b3e09cd6a4a0fe34b96a2e002a5b6a76803d1`.
- شاخه اجرای Level 1: `agent/regnaris-level-01-main-world-data` (منشعب مستقیم از main؛ هیچ تغییری مستقیماً روی main انجام نمی‌شود).
- `git log` از ۲۰ commit آخر main بررسی شد. آخرین تغییرات شامل ادغام visual-quality و زیرساخت Android/CI است.
- `git status` محلی قابل خواندن نیست: این محیط checkout محلی و ترمینال Git ندارد؛ فقط دسترسی GitHub API در دسترس است. بنابراین وضعیت working tree محلی را ادعا نمی‌کنیم.
- این سند پیش از تغییرات Level 1 از main خوانده شد. Mission Lapهای قبلی شامل مش 257×257، بهینه‌سازی هندسه، اصلاح Mercator/Burst، آب bathymetric، سنجش درزهای منطقه‌ای و بودجه موقت موبایل هستند. این موارد دوباره پیاده‌سازی نمی‌شوند؛ فقط به‌عنوان baseline و ابزار سنجش استفاده خواهند شد.
- شواهد baseline قبلی: ۹ تایل منطقه‌ای، 1,179,648 مثلث و 33,192,216 بایت مش؛ درزهای همان صحنه 3,084 نمونه، حداکثر اختلاف ارتفاع 0.000 m و افقی 0.004 m. این اعداد فقط برای صحنه آزمایشی‌اند و پوشش جهانی یا کارایی گوشی را اثبات نمی‌کنند.
- دوربین HybridProjectionCamera از قبل در runtime موجود است و گذار perspective در بازه zoom 0.78–0.98 تعریف شده؛ بازنویسی نمی‌شود.

## تصمیمات داده و بودجه
- منبع ارتفاع: NOAA ETOPO 2022، نسخه 60 arc-second فعلی، شامل توپوگرافی خشکی و bathymetry، datum عمودی EGM2008، مجوز CC0 1.0، DOI 10.25921/fd45-gt74.
- مبنای شبکه: EPSG:3857 / XYZ، RGHT v1، رزولوشن 257×257، float32 و DEFLATE؛ حفظ RGHT v1 برای سازگاری runtime. فایل‌های حجیم فقط artifact تولیدی خواهند بود و وارد Git نمی‌شوند.
- برای zoom 0–6 تعداد نظری tileها برابر 1+4+16+64+256+1024+4096 = 5,461 است. payload خام float32 برابر 5,461 × 257 × 257 × 4 = 1,442,774,356 bytes (حدود 1.344 GiB)، پیش از سربار header/manifest و پیش از فشرده‌سازی. این عدد برآورد قطعی حجم artifact نیست؛ حجم واقعی باید از اجرای cloud و اندازه‌گیری artifact ثبت شود.
- افزودن zoom 7 به‌تنهایی 16,384 tile و 4,328,587,264 bytes payload خام دیگر می‌افزاید؛ مجموع zoom 0–7 حدود 5.77 GB خام می‌شود. در نتیجه zoom 7 با بودجه فعلی 1.5 GB سازگار نیست و از build اولیه کنار گذاشته می‌شود.
- بودجه عملیاتی فعلی: حداکثر 1.5 GB برای artifact جهانی ارتفاعی و حداکثر 200 MB برای APK توسعه‌ای (حد سخت workflow فعلی 2 GB). داده جهانی در artifact جداگانه با ماندگاری محدود نگهداری و هنگام build به StreamingAssets افزوده می‌شود؛ داخل APK پایه قرار نمی‌گیرد. حجم نصب واقعی پس از ساخت APK اندازه‌گیری خواهد شد.
- 60 arc-second یعنی فاصله شبکه حدود 1.85 km در استوا. در Web Mercator، 257 نمونه روی هر tile در zoom 6 فاصله افقی حدود 2.44 km در استوا دارد؛ بنابراین zoom 6 داده جدیدتر از منبع تولید نمی‌کند و در مقیاس استوا حتی اندکی درشت‌تر از نمونه‌بندی منبع است. zoom 7 حدود 1.22 km در استواست و منبع 60s را oversample می‌کند؛ بزرگ‌نمایی بیشتر جزئیات واقعی تازه نمی‌سازد. این محاسبه باید در گزارش تولید با مشخصات raster واقعی و تغییر مقیاس عرض جغرافیایی تکمیل شود.
- زوم‌های بالاتر از 6 تا زمان افزودن منبع معتبر با وضوح بالاتر، به‌صورت overzoom/نمایش آخرین سطح واقعی یا جزئیات مشتق‌شده در runtime ارائه می‌شوند؛ نباید به‌عنوان داده ارتفاعی با وضوح واقعی معرفی شوند.
- معیار خروج داده: manifest جهانی غیرخالی، tileهای کامل در zoomهای اعلام‌شده، CRC32 و SHA-256 معتبر، metadata نسخه/اندازه/checksum، و artifact واقعی زیر سقف 1.5 GB.

## مجوزها و منابع
- NOAA ETOPO 2022: CC0 1.0 Universal؛ attribution و DOI در manifest و credits حفظ شود.
- خط ساحلی اصلی: GSHHG full resolution، منبع NOAA/SOEST؛ NOAA آن را تحت GNU Lesser General Public License معرفی می‌کند. فایل مجوز دقیق همراه بسته باید از آرشیو رسمی حفظ شود؛ تغییرات داده‌ای در صورت انتشار مشتق‌شده مستند شوند. منبع جایگزین Natural Earth 1:10m public domain است، اما برای خط ساحلی دقیق‌تر انتخاب اصلی نیست و مستنداتش محدودیت‌هایی برای بعضی سواحل و جزایر کوچک ذکر می‌کند.
- تا زمان دریافت و اعتبارسنجی آرشیو رسمی، استفاده/تولید GSHHG و سازگاری دقیق نسخه LGPL به‌عنوان تأییدشده علامت نمی‌خورد.

## معیارهای پذیرش Level 1
1. داده جهانی: تولید ETOPO به RGHT؛ پوشش tile جهانی برای هر zoom اعلام‌شده؛ CRC32/SHA-256 و manifest قابل بازتولید؛ artifact در بودجه.
2. خشکی/جزایر: ورودی برداری با مجوز روشن؛ هندسه معتبر و بدون self-intersection؛ مدیریت antimeridian و محدودیت Mercator در ±85.05112878°؛ حفظ جزایر کوچک و ثبت اختلاف خط ساحل با DEM.
3. ادغام Terrain: Polygon بر ارتفاع DEM اولویت تعیین مرز خشکی/آب دارد؛ DEM ارتفاع را در خشکی و عمق را در دریا می‌دهد؛ جزیره بدون نمونه DEM ارتفاع پایه کنترل‌شده می‌گیرد. این قانون پس از پیاده‌سازی در مستند runtime ثبت و تست می‌شود.
4. درزها: از harmonization و تست‌های موجود استفاده شود؛ آزمون جهانی و چند zoom اضافه شود. حد پذیرش اولیه ارتفاع روی لبه مشترک ≤0.05 m و اختلاف مختصات افقی ≤0.01 m؛ نرمال و روشنایی با رندر ثبت شوند.
5. Unity/camera: سه نقطه FAR/MID/NEAR و transition 0.78–0.98، فریم خراب/پرش/لرزش نداشته باشند؛ ویدیو و keyframeها artifact شوند. Software renderer فقط صحت pipeline و تکرارپذیری را می‌سنجد، نه ظاهر دقیق GPU گوشی.
6. Android: از workflow موجود license-smoke استفاده شود؛ APK و benchmark mode فقط پس از build واقعی تأیید شوند. FPS/thermal واقعی گوشی از CI استنتاج نمی‌شود. گزارش گوشی واقعی بعداً توسط کاربر ارسال می‌شود.
7. CI: آزمون‌های داده، هندسه، seam، Unity و APK در workflowهای مرتبط. معیار نهایی دو اجرای پشت‌سرهم موفق و تکرارپذیر است؛ startup_failure اجرای موفق محسوب نمی‌شود.

## وضعیت آغاز Level 1 (2026-12-22)
- مورد 1: workflow جهانی از قبل در ci.yml وجود دارد و artifact با سقف 1.5 GB تعریف شده؛ manifest committed هنوز خالی و pending-cloud-generation است. تولید جهانی موفق هنوز اثبات نشده است.
- مورد 2: pipeline برداری جهانی در main هنوز وجود ندارد؛ GSHHG به‌عنوان نامزد اصلی انتخاب شده، اما دریافت و اعتبارسنجی فایل/مجوز هنوز انجام نشده است.
- مورد 3: اتصال سراسری polygon به runtime terrain هنوز انجام نشده است.
- مورد 4: seam fix و گزارش منطقه‌ای قبلاً وجود دارد؛ آزمون جهانی/چند zoom هنوز نداریم.
- مورد 5: workflowهای رندر Unity موجودند؛ گذار و تصاویر قبلی baseline هستند و باید با داده جهانی واقعی دوباره اجرا شوند.
- مورد 6: license-smoke-apk.yml موجود است؛ ساخت APK برای شاخه جدید و benchmark telemetry هنوز تأیید نشده است.
- مورد 7: CI پایه موجود است؛ اجراهای اخیر شاخه قدیمی Level 1 عمدتاً startup_failure بوده‌اند و معیار دو اجرای سبز برآورده نشده است.
- محدودیت اجرایی: GitHub Actions runs اخیر برای چند workflow با startup_failure تمام شده‌اند. ابتدا باید دلیل startup_failure از job/run metadata روشن شود؛ این وضعیت را با تغییر کد Unity اشتباه نمی‌گیریم.


### Level 1 progress checkpoint — 2026-12-22
- Ported the reviewed GSHHG 2.3.7 polygon acquisition/rasterization/manifest work from the previous draft branch onto this main-based branch; the old branch itself was not merged.
- Geometry preparation now uses GeoPandas and Shapely to remove repeated points, repair invalid shapes, retain polygonal parts, and emit a per-level validity report. Antimeridian cutting is enabled during reprojection.
- Polygon masks are configured at 1025×1025 for zoom 0–6 (5,461 tiles), not 257×257, to reduce loss of small islands. Runtime stores decoded masks as single-channel R8 textures where supported, with RGBA fallback and a 24-texture cache ceiling.
- Polygon land/water classification is now authoritative in the terrain/water shaders. Conflicting DEM sign is clamped to sea level for the affected vertex; polygon-water fragments are excluded from terrain and included in the bathymetric water surface.
- CI now contains a GSHHG global mask job, a 500 MB derived-mask artifact ceiling, global XYZ coverage checks for both RGHT and polygon manifests, and a Gitleaks action in the validation job.
- Data volume decision: ETOPO RGHT remains zoom 0–6 at 257×257 float32. Raw sample payload is 1,442,774,356 bytes (~1.344 GiB); actual compressed artifact size remains unmeasured until the cloud run. Polygon masks are 1025×1025 PNG-L and must remain below 500 MB compressed.
- Validation state: no cloud generation run or CI success has yet been confirmed for this branch. GSHHG geometry validity, mask-to-DEM mismatch percentage, Unity shader compile/render, camera transition, APK, and Android profiling remain unverified.
- Tooling limitation: the connected GitHub API can update remote refs, but this session has no local clone or network access to run git status or the Gitleaks binary locally. Gitleaks is configured as a CI gate; it is not claimed to have been run locally before the earlier remote commits.

### CI run 1 — 2026-12-22 (failed; fixes applied)
- Run 51004963881 reached the Python validation job. The toolchain installed successfully; the environment doctor failed in unit tests before Gitleaks and subsequent checks could run.
- Root causes: (1) indentation error in test_land_water_manifest.py; (2) existing RGHT manifest fixtures did not yet declare tileFormatVersion after the stricter schema change. The failures were fixture/schema synchronization issues, not data-generation results.
- Fixes applied on this branch: corrected fixture indentation; updated test_manifest fixtures with tileFormatVersion, per-tile formatVersion, sizeBytes and crc32; refreshed RGHT size/CRC/version metadata after shared-edge harmonization; runtime now checks the manifest size/version/CRC metadata.
- No data-generation job ran in that failed attempt because validation failed. No CI pass is claimed. A new [data] push will rerun the validation and global data jobs.

### CI run 2 — 2026-12-22 (failed; one contract test corrected)
- The geodata suite passed: 123 tests, including the new RGHT manifest and GSHHG land-water tests. This was the first successful execution of the Level 1 geodata tests.
- The environment doctor then failed one pre-existing runtime-contract test because validate_project.py still expected the old Android job dependency list and did not know about the new polygon artifact dependency.
- Updated the contract validator to require polygon-land-water-data as a successful prerequisite. No test was removed or weakened.
- The global data build jobs remained skipped because the validation job failed. A new [data] push will rerun the full gate.

### CI run 3 — 2026-12-22 (Gitleaks setup failure; corrected)
- The environment doctor passed, including all 123 geodata tests and project/natural-only validators.
- The Gitleaks action failed before scanning because the CI job unpacked a source tarball without a .git directory; the action requires Git history and therefore reported a repository scan failure (not a secret finding).
- Replaced the tarball extraction step with actions/checkout@v4 and full history (fetch-depth 0). This gives Gitleaks the Git metadata it requires and removes the unnecessary token-based archive download.
- Global data generation was skipped because the Gitleaks gate failed. The next [data] run will retry the scan and then launch ETOPO/GSHHG generation.

### CI retry after Gitleaks checkout fix
- A single new [data] push will now run the checkout-backed Gitleaks scan, full geodata tests, and the cloud ETOPO/GSHHG jobs. No further commits will be pushed until this run completes.

### CI run 4 — 2026-12-22 (checkout failed; SHA-256 repository format fix)
- The Gitleaks action was correctly configured to scan Git history, but checkout failed before it ran: the repository uses SHA-256 Git object IDs while the runner initialized a SHA-1 repository (fatal: mismatched algorithms: client sha1; server sha256).
- Added a pre-checkout Git configuration setting init.defaultObjectFormat=sha256. This matches the repository object format and allows the checkout action to fetch its refs.
- No source-code or credential issue caused this failure. Data generation remains unstarted because the secret-scan prerequisite did not pass.
- Next [data] push will retry checkout, Gitleaks, and then the ETOPO/GSHHG cloud builds.


### Level 1 loop checkpoint — 2026-12-22 (validator correction)
- Re-read this file and the latest branch commit history before continuing. The active Level 1 branch is `agent/regnaris-level-01-compile-fixes`; its parent chain retains the main-based Level 1 data/runtime work. No changes were made to `main`.
- Remote GitHub branch metadata confirms the current branch head; a local `git status` cannot be obtained through the connected GitHub API (there is no local checkout exposed in this session). Do not report a clean local working tree.
- The latest validation run 51012395261 failed only in the newly added declaration-count guard. The guard used over-escaped regular expressions, so it searched for literal backslash sequences and reported zero matches even though the declarations were present. The 123 geodata tests, 21 natural-only/render tests, manifest validation, and other project checks all passed before this final static guard.
- Corrected the guard to count exact source tokens rather than regex patterns. It still enforces exactly one declaration for each land-water field/texture/sampler and does not weaken or remove the check.
- The earlier global generation run 51007398693 is still reported in_progress; its polygon and natural-overlay jobs have shown no step transition across repeated checks. The connected GitHub tools expose no cancel-run action, so this run cannot be cancelled from this session. Its terrain-data artifact exists (1,200,727,657 bytes); polygon and natural artifacts have not yet been confirmed.
- The first validation attempt on the corrected declaration guard is pending. A consolidated `[data]` commit will trigger the global jobs again after the guard is fixed. Gitleaks remains a required CI gate; no secret values are included in source or documentation.
- No Unity compile, Unity render, Android APK, phone benchmark, global seam, or full polygon-vs-DEM mismatch result is claimed from these static checks.


### Level 1 loop — consolidated cloud retry trigger
- The false-negative declaration guard is corrected to exact token counts. A fresh CI run must pass this guard before any global data jobs are considered valid.
- Re-trigger the ETOPO, GSHHG and natural-overlay workflows from the corrected branch head using a single `[data]` commit. The previous long-running run cannot be cancelled via the currently exposed GitHub connector; the workflow's per-branch concurrency groups are configured with `cancel-in-progress: false`, so the older jobs may continue consuming runner capacity. This is a tooling limitation, not a successful cancellation.
- Do not interpret the existing ETOPO artifact as proof that the current corrected source revision completed a reproducible two-run acceptance test.


### Level 1 loop checkpoint — geodata CI profile and GSHHG license retention
- A dedicated retry branch `agent/regnaris-level-01-geodata-fast-ci` was created from the corrected Level 1 branch. The previous branch's data jobs remained active for an extended period; the GitHub connector does not expose a cancel-run operation. The retry branch gives the jobs a separate Actions concurrency key.
- The full graphics toolchain (Blender, FFmpeg, OpenCV, PyTorch, LPIPS, PyMeshLab and related packages) was being installed independently in all three data-generation jobs even though those jobs only require the geodata stack. Added `setup.sh --ci-geodata` to install and verify only pinned NumPy, Rasterio, Fiona, GeoPandas, Shapely, Pillow and boto3; the main validation/doctor path keeps the full graphics stack. The three global data jobs now use the lightweight profile. This is a pipeline-efficiency change, not a claim that the cloud build has passed.
- GSHHG artifact provenance was inconsistent: the source downloader extracted license/readme files, but the mask generator copied only the source manifest, while the third-party register said license text was retained. The generator now copies the declared license files into `licenses/`, records their retained paths, and the manifest validator rejects a derived artifact missing those files. Added a unit test for the missing-license case. The original source ZIP remains unbundled; its URL and SHA-256 are retained in provenance.
- Next acceptance run is triggered from this branch after these changes. Gitleaks must pass before geodata tests and global data jobs proceed. The prior successful Python/project validation run is on the other branch and does not validate these latest edits.


### Level 1 CI acceptance — lightweight validation path (2026-12-22)
- The GSHHG provenance writer's newline escaping was corrected: it now writes a valid JSON newline rather than literal backslash-n text. The corrected generator is included in the current branch head.
- Main CI validation now uses the geodata-only profile for its geospatial tests and repository contracts. The full graphics/environment doctor remains a separate workflow, so data CI no longer installs the graphics stack just to validate geodata. This separates responsibilities without removing tests.
- On the corrected source head, the CI validation job passed Gitleaks, all 123 geodata tests, terrain manifest validation, project validation, all 21 natural-only/render tests, and natural-only asset validation. Unity license and EditMode jobs were skipped because the required Unity license credentials are not available to the workflow; no Unity compilation pass is claimed.
- The previous CI run's global data jobs were skipped because the trigger commit did not include the `[data]` marker. The next commit deliberately carries that marker to start the actual world-data builds from this corrected head.


### Level 1 loop — GSHHG acquisition failure and source correction
- The first global Polygon job on run 51017457261 failed before rasterization. Its log shows the NOAA NCEI URL now returns HTTP 404 and the SOEST URL timed out. This is a source-host availability failure, not a geometry or rasterization failure.
- Checked the upstream GSHHG 2.3.7 release metadata. The GenericMappingTools release publishes the exact shapefile ZIP with SHA-256 `8dbbe7e071e77e9e75f2d639239099ebca8d5c16d6a07df8169729d49f15cf41`. The downloader now tries this upstream release mirror first, retains SOEST as fallback, and rejects any archive that does not match the published checksum. Added tests for mirror selection and tampered-cache rejection. Sources: GenericMappingTools release 2.3.7 and the Cartopy maintainer's current source URL notes.
- No Polygon masks were generated in the failed run; its generation, validation, budget and upload steps were skipped. Do not count this attempt as a coastline dataset result.
- The ETOPO and natural-overlay jobs from run 51017457261 are still active; wait for their completion before triggering another full data run to avoid duplicating those jobs.


### Level 1 retry — restart all data jobs only after GSHHG mirror fix
- Run 51017457261 validated the repository, but its Polygon acquisition failed: the old NOAA endpoint returned 404 and the SOEST server timed out. The same run's terrain and natural jobs were subsequently cancelled when newer commits superseded the branch head; they are not successful data builds.
- Corrected the GSHHG downloader to use the GenericMappingTools 2.3.7 release asset first, verify its published SHA-256 before extraction, and use SOEST only as fallback. Added a unit test for the verified release URL and rejection of a tampered cached ZIP. Updated THIRD_PARTY_DATA.md to record the upstream mirror and exact release checksum.
- The previous CI run was cancelled during a rapid sequence of corrective commits. From this checkpoint, avoid further commits until the next complete validation/data run has finished, so the generated artifacts are not cancelled by superseding pushes.


### Level 1 loop — polygon mask encoding defect fixed (2026-12-22)
- A code review of the Terrain/Water shaders found a blocking mask-format mismatch: the generator previously wrote land pixels as byte value 1, but Unity samples the R8/PNG channel as normalized UNorm and both shaders classify land at 0.5. Byte 1 therefore samples as approximately 0.0039 and is treated as water. This would invert coastline rendering despite valid PNG files and SHA-256 checks.
- Corrected the polygon-mask contract to water=0, land=255; normalized R8 sampling is therefore 0.0/1.0, matching the existing shader threshold. Updated generator documentation, manifest `sampleMeaning`, and explicit `sampleEncoding=UNorm8-0-water-255-land`. The manifest validator checks the encoding and rejects any PNG pixel value outside {0,255}. Unity's LandWaterTileLoader now rejects manifests with an incompatible sampleEncoding.
- Updated hierarchy rasterization and PNG fixture tests to expect 255 for land, added manifest rejection tests for legacy 0/1 encoding, and corrected the invalid-pixel assertion message. Shader comments now document the UNorm8 contract. These changes are committed but require the next CI run to confirm.
- The previous global run 51018407483 has shown no step transition in the polygon and natural raster-generation stages since 09:08:57Z; by the last check it was over 25 minutes without an observable step advance. The GitHub connector has no direct cancel-run operation. The CI workflow has run-level `cancel-in-progress: true`, so the next consolidated push is intended to supersede that stale run and start a fresh run from the corrected mask contract. The generator does not yet expose a durable per-tile resume journal; a cancelled run may need to regenerate its tiles.
- The ETOPO artifact from run 51018407483 remains valid and successful: 1,200,727,657 bytes; global manifest/file/coverage validation passed. Do not count the incomplete Polygon or natural-overlay jobs as outputs.
- Local pre-commit execution is unavailable in this session because there is no local Git checkout or shell. Gitleaks is retained as a mandatory CI step and has passed on the immediately preceding validated source revision; the new commits must pass it again. No credentials or secret values were introduced by these changes.


### Level 1 — Android benchmark implementation and static acceptance (2026-12-22)
- Added a Development-build-only benchmark component. It follows a repeatable camera route from far to near and back, includes the existing 0.78–0.98 perspective transition, warms up for 3 seconds, measures for 30 seconds, and writes timestamped JSON and TXT reports under `Application.persistentDataPath/REGNARIS-Benchmark`.
- Report fields include device model/OS/CPU/GPU, performance tier, frame samples, average FPS, worst-1%-average-frame-time and derived 1%-low FPS, frame time, managed/allocated/reserved memory, runtime Mesh/Texture memory estimates, vertices/triangles, tile load time, resident/pending/failed tile counts, graphics-memory capacity, and Android thermal status where the API is available. The mesh/texture totals are Unity runtime object-memory estimates and are not a driver-specific live VRAM counter; the report explicitly separates graphics-memory capacity from these asset estimates.
- Instrumented TerrainTileStreamingController with end-to-end tile load durations from file-read scheduling through tile residency, average/last/total duration and failed tile count.
- Connected the benchmark UI only to Editor/Development builds and changed the generated Android test APK to include Development instrumentation. Added a Persian install/run/report-retrieval guide and seven static contract tests.
- CI initially found one guide-contract assertion mismatch (the guide did not show the actual timestamped `benchmark-*.json/.txt` naming). Added concrete filename examples. Corrected the existing project contract validator to recognize the new Low/Balanced/High tile budgets. The current rerun must confirm these changes.
- Quality/performance budget was reduced to respect the provisional 1.5M triangle ceiling for 257x257 tiles (131,072 triangles per tile): Low 9 tiles = 1,179,648 triangles; Balanced 10 = 1,310,720; High 11 = 1,441,792. At the prior measured regional mesh payload of 33,192,216 bytes for 9 tiles plus 264,196 bytes per bathymetry texture, code-derived mesh+height-texture estimates are 35,569,980 bytes (Low), 39,522,200 bytes (Balanced), and 43,474,420 bytes (High). These estimates exclude imported terrain/PBR textures, Unity overhead, and GPU-driver allocations; they are not a phone measurement.
- Frame targets by tier: Low 30 FPS, Balanced 45 FPS, High 60 FPS. Low/Balanced/High also differ in LOD bias, shadow distance, anti-aliasing, concurrent reads, maximum zoom radius and tile cap.
- Actual phone FPS, thermal behavior, GPU memory consumption, and Unity APK health remain unverified until a Development APK is built with credentials and run on a physical Android device.
- Main was verified restored to the original Level 1 starting SHA `5f8449b071742a1d31490b84b25b3e09cd6a4a0fe34b96a2e002a5b6a76803d1`; benchmark implementation stays on `agent/regnaris-level-01-android-benchmark`.
