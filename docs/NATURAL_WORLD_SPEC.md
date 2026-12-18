# REGNARIS natural-world specification

## Non-negotiable content rule

The rendered world contains natural features only. Do not add human settlements or infrastructure as map objects, overlays, labels, icons, or layers.

Explicitly excluded:
- Cities, towns, villages, settlements, houses, and all other buildings
- Roads, highways, railways, bridges, ports, airports, and power lines
- Farms, plantations, managed fields, industrial areas, mines, and quarries
- Dams, canals, reservoirs created by people, and other engineered structures
- Political borders, administrative boundaries, and labels for human places

## Natural feature layers

| Layer | Content | Data requirement |
|---|---|---|
| Elevation | Mountains, peaks, hills, ridges, valleys, plateaus, cliffs, plains, dunes | Global DEM / DTM |
| Bathymetry | Ocean floor, trenches, shelves, seamounts | Global bathymetry |
| Vegetation | Forest, woodland, shrubland, grassland, sparse vegetation | Natural land-cover classification |
| Climate biomes | Desert, savanna, temperate, boreal, tropical, tundra | Climate normals plus ecological classification |
| Snow and ice | Seasonal snow, permanent snow, glaciers, ice sheets, sea ice | Snow/ice observation products |
| Inland water | Natural rivers, lakes, wetlands, marshes, floodplains | Hydrography and wetland inventories |
| Coast and geology | Beaches, dunes, reefs, cliffs, exposed rock, volcanic landforms | Coastline, geology, and geomorphology datasets |

## Rendering rules

- Terrain geometry must come from validated elevation samples.
- Forests and other vegetation must be placed only where natural land-cover data supports them.
- Use biome-specific vegetation density and species silhouettes. Do not cover lakes, glaciers, bare rock, or desert surfaces with forest instances.
- Snow must follow elevation, latitude, climate, and available snow/ice data. A height-only snow threshold is a visual fallback, not a global snow model.
- Rivers and lakes must follow hydrographic source geometry. Do not invent a river network from random lines.
- Procedural detail may add local texture, small rocks, grass, and visual variation. It must not invent major terrain forms or biome boundaries.
- Human-made and agricultural land-cover classes must not render as human objects or cultivated patterns. Where source coverage is anthropogenic, show the natural terrain base with a documented biome estimate, or leave the biome layer neutral if no defensible estimate exists.
- Keep a source record for every layer: dataset, version/date, resolution, licence, CRS, classification mapping, vertical datum where relevant, and NoData policy.

## Current data status

- NOAA ETOPO 2022 supplies global elevation and ocean bathymetry. It does not supply vegetation or ecological biome classes.
- The current verified terrain artifact is a terrain base, not a complete natural-world dataset.
- A natural land-cover generator and runtime loader are now present. WorldCover COGs are indexed for remote reads. A 100 m forest-management source is being downloaded for a conservative unmanaged-forest mask. HydroRIVERS is scheduled in the same global data job. The combined natural artifact has not yet completed validation.
- The current base terrain shader uses neutral terrain colours. It does not infer forests or snow from elevation alone. Snow and vegetation rendering must wait for validated source masks.
- ESA WorldCover 2021 v200 is the selected land-cover source. Its public COG tile index is generated for remote HTTP range reads. Cropland and built-up classes are always excluded. Forest class 11 from the experimental 2020 forest-management map is the only accepted tree-cover evidence. WorldCover snow/ice is treated as an observation class. Shrubland, grassland, mangrove, bare ground, water, and wetlands remain transparent until their independent evidence masks are available.
- The optional Unity natural-mask loader and shader integration are implemented. They have passed structural checks, but Unity has not compiled them. Do not mark the natural-world map complete until each planned layer has source data, runtime integration, validation, and an in-engine visual test.

## Implementation order

1. Preserve and validate the global elevation/bathymetry base.
2. Add natural land-cover and biome source data with explicit class mapping.
3. Add hydrography, wetlands, coast, and inland water.
4. Add snow and ice observations and climate-aware snow rendering.
5. Add scalable vegetation instances and natural surface materials.
6. Validate biome boundaries, coastlines, NoData, LOD transitions, memory use, and Android performance.
7. Test the final scene on the target Android device before release.

## Polar coverage gap

ESA WorldCover does not provide the required Antarctic land-cover coverage, and GLWD v2 covers only approximately 56°S to 84°N. The current natural overlay therefore does not contain a verified Antarctic ice-sheet mask. Antarctica remains elevation-only until a suitable open, licensed polar ice dataset is integrated. Do not infer permanent ice from elevation alone.

### Antarctic ice source candidate

The SCAR Antarctic Digital Database (ADD) v7.13 is a suitable candidate for a polar ice mask. The British Antarctic Survey states that the data are CC BY 4.0 and include Antarctic coastline polygons, ice-shelf fronts, grounding lines, and rock outcrop data. The intended mask must use only ice-covered land and ice-shelf polygons, then subtract rock outcrops and sea areas. Do not import ADD station, camp, place-name, or other human-presence layers. This source is not yet integrated.

- Source: https://www.bas.ac.uk/project/add/
- Data catalogue: https://lantern.data.bas.ac.uk/items/e74543c0-4c4e-4b41-aa33-5bb2f67df389/

The current XYZ tile scheme uses Web Mercator and clips latitude beyond approximately 85.0511° north and south. A complete Antarctic or Arctic surface requires a separate polar-cap projection or a different global projection. The ADD candidate can support Antarctic coastal data inside the current limit, but it cannot fill the clipped polar cap.
