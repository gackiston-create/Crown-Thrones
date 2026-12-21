# REGNARIS — Ten-Level World Map Delivery Plan

## Non-negotiable output contract

Every level preserves a complete, connected global world. A regional preview is a quality test only; it is never presented as the whole map. The target is a natural-only 3D world map at or above the visual standard of the supplied Victoria 3 references, with no human-made map content at any zoom.

The existing hybrid orthographic-to-perspective camera is retained and integrated, not replaced.

## Ten cumulative levels

Each level upgrades all five world layers while preserving the previous level as a recoverable baseline.

1. **Global world foundation** — complete global land/ocean surface, authoritative polygon coastline and island topology, ETOPO elevation/bathymetry, geographic identity, XYZ coverage, stable tile boundaries, and a reliable natural-only runtime baseline.
2. **Terrain form** — improved relief sampling, slope-aware geometry, ridges, valleys, plateaus, plains, cliffs, and tile-edge normal continuity.
3. **Coast and shallow water** — accurate coastal transitions, shelves, beaches, estuaries, lakes, wetlands, and bathymetric depth gradients.
4. **Natural hydrology** — global river and lake integration, drainage continuity, river hierarchy, deltas, and water/terrain interaction.
5. **Biome foundation** — evidence-based forests, shrublands, grasslands, tundra, deserts, wetlands, snow, and ice; unknown data remains unknown.
6. **Surface materials** — geology-aware ground materials, physically based natural surfaces, terrain masks, and multi-scale texturing.
7. **Natural detail** — vegetation distribution, forest silhouettes, rock formations, erosion detail, and procedural instancing; no structures.
8. **Atmosphere and lighting** — high-quality sunlight, shadows, atmospheric depth, clouds, water response, and distance-aware visual hierarchy.
9. **Streaming and mobile optimization** — adaptive LOD, memory budgets, asynchronous loading, stable frame pacing, and measured Android performance.
10. **Visual integration and final polish** — global-to-close camera continuity, cross-layer consistency, reference-camera visual gates, artifact validation, and final Android acceptance.

## Level 1 — Global world foundation

### Required result

A complete global world surface with reliable geographic topology and elevation, not a local showcase. All continents, islands, coastlines, and ocean areas must be represented. Polygon geometry is the authoritative source for land/water boundaries; DEM data supplies elevation and bathymetry. Texture/mask data may support classification but must not silently replace coastline geometry.

### Polygon topology source

The Level 1 land/water boundary is now assigned to GSHHG 2.3.7 full-resolution closed polygons. The acquisition tool extracts only the natural shoreline hierarchy: L1 land/ocean, L2 lake/land, L3 island-in-lake, L4 pond-on-island, and L5 Antarctic ice-front. L6 grounding-line data is retained as an unselected alternative. Political borders and other human-made layers are not imported. The source is LGPL-licensed and its attribution, archive checksum, and hierarchy are retained in a source manifest.

A new global tile-preparation path converts that hierarchy into aligned one-channel XYZ masks. ETOPO remains the elevation/bathymetry source; polygon topology is authoritative for the land/water classification. This separation prevents elevation resampling from becoming the sole definition of coastlines. The output pipeline has an independent manifest validator for file hashes, PNG mode/dimensions, categorical values, provenance, and exact global XYZ coverage.

The polygon mask runtime path is now connected to terrain tile streaming and the terrain shader. The actual global artifact still needs to be generated and validated; coastline render inspection, camera regression review, and Android acceptance remain open Level 1 gates.

### Architecture

- **Polygon-dominant surface definition:** coastline and island outlines define land/water topology. Preserve source geometry and topology; do not smooth, merge, or move islands by visual guess.
- **Elevation:** NOAA ETOPO 2022 remains the global baseline (EGM2008). It supplies elevation and bathymetry, not land-cover truth.
- **Projection and tiling:** Web Mercator XYZ remains the runtime tile address scheme. Keep geospatial calculations in double precision and convert to local Unity coordinates only after applying a nearby world origin.
- **Tile continuity:** shared edge samples must match exactly. LOD transitions must not introduce cracks, gaps, or visible tile borders.
- **Camera:** preserve the existing orthographic-to-perspective transition.
- **Natural-only content:** no cities, buildings, roads, farms, ports, bridges, political boundaries, or other human-made features. Excluded/unknown land-cover classes remain transparent.
- **Mobile:** keep tile payloads and resident memory bounded; measure on Android rather than assuming desktop performance transfers.

### Level 1 acceptance gates

1. Every declared zoom has every XYZ tile. At zoom z, exactly 4^z tile identities must be present.
2. Every tile passes manifest identity, SHA-256, RGHT header, DEFLATE, CRC32, and sample-range checks.
3. Adjacent tile edge samples are identical; no visual seam is accepted.
4. Global coverage includes both hemispheres, all continents and islands, and ocean bathymetry within the projection's supported latitude range.
5. Coastline and island geometry comes from an attributed authoritative polygon source; no inferred hand-drawn corrections.
6. No human-made map objects or labels are included.
7. The existing camera transition remains intact.
8. The global dataset is not marked production-ready until a real global artifact passes validation and a Unity render review.

### What this level does not claim

The current repository README records that a global ETOPO artifact has existed, but the latest global natural-world overlay had not passed validation and no APK had been built at the time of the baseline audit. A successful Python data job alone does not prove Unity compilation, final visual quality, or Android readiness. Level 1 is complete only after the actual global artifacts and runtime render satisfy the gates above.
