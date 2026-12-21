# REGNARIS repository map

- `Assets/Regnaris/Runtime/`: Unity runtime systems for geography, terrain, streaming, camera and rendering.
- `Assets/Regnaris/Editor/`: Editor-only build and preview entry points.
- `Assets/Regnaris/Tests/`: Unity Editor tests.
- `Assets/StreamingAssets/`: runtime data shipped with the Unity project.
- `Data/Manifests/`, `Data/Schemas/`: checked-in terrain manifests and schemas.
- `Tools/geodata/`: source acquisition, geospatial processing, RGHT generation/validation and tests.
- `Tools/ci/`: CI validators, render/video/mesh checks and test helpers.
- `Tools/requirements/`: pinned optional graphics-validation dependencies.
- `.github/workflows/`: CI, license smoke, regional previews and environment checks.
- `.github/actions/`: shared composite setup actions.
- `ProjectSettings/`, `Packages/`: Unity project configuration; intentionally unchanged.
- `docs/`: architecture, data-source, development and release documentation.
- `BuildData/`, `Builds/`: generated local/CI outputs; do not commit generated binaries or renders.
- `reference/`: human-readable visual reference specification. Binary user references are not present in this branch.
