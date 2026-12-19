# REGNARIS Development Laps

Branch: `agent/regional-preview-self-trigger`
Scope: repository, terrain data pipeline, mesh geometry, camera, shaders, rendering and delivery.

## Counters

- Package A (photorealistic graphics + true 3D geometry): **2 / 100**
- Package B (bug-fixing): **1 / ~10**
- Package C (render generation and delivery reliability): **1 / ~10**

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

A lap is counted only after a code/data improvement is committed, its workflow finishes, the produced images/logs are inspected, and the result is recorded here.
