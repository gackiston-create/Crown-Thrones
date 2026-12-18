# REGNARIS architecture

## Runtime
Unity hosts the runtime. C# owns application state, scene objects, streaming decisions, and platform integration. Use Burst jobs for data-parallel CPU work. Use HLSL and compute shaders only when profiling shows a GPU advantage and a supported fallback exists. Native C++ plugins are not part of the default architecture.

## Geographic model
Source data uses geographic coordinates with an explicit CRS and vertical datum. Runtime addressing uses Web Mercator XYZ tiles. Web Mercator is not suitable for accurate area or distance measurement at high latitudes. Simulation calculations that require geodetic accuracy must use an appropriate geodesic or local projection.

## Precision
Keep projected coordinates in 64-bit values outside Unity transforms. Do not put raw global projected coordinates into scene transforms. Convert nearby tiles to local Unity metres relative to a moving origin. A future origin-rebasing service must move loaded roots without changing their stable tile identity.

## Terrain
A terrain tile contains stable XYZ identity, raster dimensions, sample layout, elevation scale, vertical datum metadata, and matching edge samples. The initial mesh builder is a CPU reference implementation. Production work must add asynchronous loading, Burst jobs, seam validation, LOD, memory budgets, and unload rules.

## Camera
Use one projection matrix that blends from orthographic to perspective. Blend 0 is orthographic. Blend 1 is a standard perspective projection. Expose zoom as a normalized value so input, UI, and automated camera tests can drive it independently.

## Rendering
URP is the target pipeline. Use scalable quality tiers. Do not rely on desktop-only effects for Android. Expensive effects must be optional and controlled by device capability and quality tier.

## Data pipeline
Prepare and validate data before runtime: inspect source CRS and vertical datum, normalize and reproject rasters, build tile pyramids, preserve edge continuity, emit a versioned manifest, and detect missing, duplicate, corrupt, and out-of-range tiles.

The current Python package provides XYZ/Web Mercator primitives and tests. GDAL raster processing and production dataset packaging are not implemented yet.


## 8. Water and NoData

The terrain mesh builder omits every quad that touches a NoData height sample. This prevents invalid ocean or missing-data cells from becoming zero-height land. A separate world-scale water plane sits at the zero-metre sea level. Terrain above sea level occludes water; bathymetry and empty ocean coverage remain below the water surface. A future water system can replace the simple surface shader without changing the terrain tile format.


## Mobile performance profile

The runtime selects a conservative quality tier from reported system RAM, graphics memory, and CPU core count. The profile controls frame-rate target, LOD bias, shadow distance, anti-aliasing, file-read concurrency, terrain radius, and resident tile budget. A low-memory notification reduces the streaming budget. These values are starting limits and must be tuned with device profiling; they are not benchmark claims for a specific phone.

Compute-shader support and Vulkan availability are recorded as separate capabilities. The runtime must not assume that Vulkan or compute support makes a high-cost effect suitable for a mobile device.
