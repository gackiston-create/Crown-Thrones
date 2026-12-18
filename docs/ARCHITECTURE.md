# REGNARIS architecture

## Runtime

Unity 6000.7.0f1 hosts the Android runtime. C# owns application state, scene objects, streaming decisions, input, and platform integration. Burst jobs build terrain vertex buffers. URP and HLSL render terrain and water. Native C++ plugins are not part of the default architecture.

## Geographic model

Source elevation uses ETOPO 2022 with its documented EGM2008 vertical datum. Runtime addressing uses Web Mercator XYZ tiles. Web Mercator is not suitable for accurate area or distance measurement at high latitudes. Simulation calculations that require geodetic accuracy must use an appropriate geodesic or local projection.

## Precision and origin rebasing

Keep projected coordinates in 64-bit values outside Unity transforms. Do not put raw global projected coordinates into scene transforms. Convert nearby tiles to local Unity metres relative to a moving origin. The runtime rebases resident and staged tile roots when the camera moves. Stable XYZ tile identity does not change during rebasing.

## Terrain data and mesh pipeline

The global terrain source is NOAA ETOPO 2022 at 60 arc-seconds. The geodata pipeline converts the elevation and bathymetry raster into RGHT tiles. Each tile has a versioned header, DEFLATE payload, CRC32, and manifest SHA-256. The manifest records XYZ identity, resolution, elevation range, and vertical datum.

The runtime loads the manifest from Android StreamingAssets or a persistent data directory. It validates tile paths, checksums, payload integrity, dimensions, and elevation metadata. File reads run asynchronously. Burst jobs build mesh vertices. The streamer stages new tile sets and keeps the old visible set until the requested coverage is ready. It removes NoData quads, handles world wrapping, rebases coordinates, and averages normals at shared tile edges.

The terrain mesh resolution is controlled by the manifest. The current global ETOPO package contains 5,461 tiles at 257 samples per side. The source package is generated in CI and is not committed to the repository.

## Camera and input

One camera projection matrix blends from orthographic to true perspective. Blend 0 is orthographic. Blend 1 is standard perspective. Zoom is normalized and maps to the available terrain zoom levels. The camera remains top-down during the global view and tilts during close zoom.

The Input System controller supports one-finger pan, two-finger pinch zoom, mouse drag, and mouse-wheel zoom. Camera movement updates the geographic center and refreshes the tile request.

## Natural-world content policy

REGNARIS renders natural geography only. Allowed content includes mountains, hills, ridges, valleys, cliffs, plains, deserts, dunes, forests, grasslands, tundra, wetlands, natural lakes, rivers, waterfalls, glaciers, snow, ice, volcanic landforms, beaches, reefs, and natural rock formations.

Do not add cities, villages, settlements, buildings, roads, railways, ports, farms, industrial sites, power lines, dams, or other human-made map features. Do not add political or administrative borders or human-place labels. Where source data identifies built or agricultural classes, exclude those classes. Do not re-label uncertain human-modified land as a natural feature.

Elevation data alone does not identify forests, grasslands, wetlands, snow cover, or other biomes. The separate natural-world pipeline uses ESA WorldCover, a forest-management mask, GLWD v2, and HydroRIVERS. It accepts unmanaged forest only where the forest-management source supports that class. It excludes cropland and built-up WorldCover classes. It accepts GLWD natural water, wetland, and mangrove classes under a conservative class policy. HydroRIVERS is filtered by GLWD to remove lines over reservoirs and other excluded water classes. Observed WorldCover snow/ice is retained; elevation alone never creates snow.

Shrubland, grassland, bare ground, and some other WorldCover classes remain transparent until independent naturalness or geology evidence is supplied. GLWD does not cover Antarctica. The natural layer is therefore incomplete by design where evidence is missing. Do not claim global biome coverage until each class has a valid source, provenance, and validation.

## Natural surface rendering

The terrain shader uses elevation, slope, lighting, and low-amplitude surface noise. It blends a data-backed RGBA natural mask per terrain tile. The mask is loaded only for active terrain tiles, verified by SHA-256, and held in a bounded LRU texture cache. Missing or excluded classes remain transparent and reveal the underlying terrain shader. Procedural noise adds surface detail only; it must not invent large landforms or biome boundaries.

## Water and NoData

The terrain mesh builder omits every quad that touches a NoData height sample. This prevents invalid ocean or missing-data cells from becoming zero-height land. A separate world-scale water surface sits near zero-metre sea level. Terrain above sea level occludes water; bathymetry and empty ocean coverage remain below the water surface. Natural inland water and wetland masks are separate surface overlays.

## Mobile performance profile

The runtime selects a conservative quality tier from reported system RAM, graphics memory, and CPU core count. The profile controls frame-rate target, LOD bias, shadow distance, anti-aliasing, file-read concurrency, terrain radius, and resident tile budget. A low-memory notification reduces the streaming budget. These values are starting limits and must be tuned with device profiling; they are not benchmark claims for a specific phone.

Compute-shader support and Vulkan availability are recorded as separate capabilities. The runtime must not assume that Vulkan or compute support makes a high-cost effect suitable for a mobile device.

## Data pipeline and validation

The Python geodata tools inspect source CRS and vertical datum, normalize and reproject rasters, build tile pyramids, preserve edge continuity, emit versioned manifests, and detect missing, duplicate, corrupt, and out-of-range tiles. Unit and integration tests validate tile geometry, RGHT integrity, natural class mapping, source selection, and manifest policy.

## Validation boundary

Repository and Python CI checks do not prove that Unity C# scripts compile, that URP shaders compile, or that the Android runtime performs correctly. Unity EditMode tests, an Android APK build, visual rendering review, and profiling on the target phone remain required release gates.
