# REGNARIS Development Laps

Branch: `agent/regional-preview-self-trigger`
Scope: repository, terrain data pipeline, mesh geometry, camera, shaders, rendering and delivery.

## Counters

- Package A (photorealistic graphics + true 3D geometry): **2 / 100**
- Package B (bug-fixing): **0 / ~10**
- Package C (render generation and delivery reliability): **0 / ~10**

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

A lap is counted only after a code/data improvement is committed, its workflow finishes, the produced images/logs are inspected, and the result is recorded here.
