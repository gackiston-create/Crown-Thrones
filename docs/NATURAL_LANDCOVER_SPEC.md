# REGNARIS natural land-cover specification

## Candidate source

- Dataset: ESA WorldCover 2021 v200.
- Provider: ESA WorldCover consortium.
- Reference year: 2021.
- Resolution: 10 m at the equator.
- CRS: EPSG:4326.
- Delivery: 3 x 3 degree Cloud-Optimized GeoTIFF tiles.
- License: Creative Commons Attribution 4.0 International.
- DOI: https://doi.org/10.5281/zenodo.7254221
- Official access and attribution: https://esa-worldcover.org/en/data-access
- Product manual: https://worldcover2021.esa.int/data/docs/WorldCover_PUM_V2.0.pdf

Required map attribution:

> © ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium

The source contains 2,651 tiles. Its global source collection is about 117 GB. Do not copy the full source collection into the Android package. Process tiles into a compact, multi-resolution categorical layer.

## Natural-only class policy

WorldCover class values are categorical identifiers. Do not interpolate them as continuous elevation values.

| Value | Source class | REGNARIS policy |
|---:|---|---|
| 10 | Tree cover | Render only where the Global Forest Management Type Map marks unmanaged naturally regenerating forest (class 11) and GHM v3 reports an all-threats score of exactly 0.0. |
| 20 | Shrubland | Keep transparent until an independent naturalness mask is available. |
| 30 | Grassland | Keep transparent until an independent naturalness mask is available. |
| 40 | Cropland | Exclude. Never render cultivated fields or crop patterns. |
| 50 | Built-up | Exclude. Never render buildings or settlements. |
| 60 | Bare / sparse vegetation | Natural bare-ground candidate. Use with terrain and geology checks. |
| 70 | Snow and ice | Observed snow/ice. It may include seasonal snow; optional climate data can filter it. |
| 80 | Permanent water bodies | Accept only with independent natural hydrography evidence. The active GLWD v2 source supplies conservative natural water classes and excludes reservoirs. |
| 90 | Herbaceous wetland | Accept only with an independent natural wetland inventory. GLWD v2 supplies the active natural wetland layer. |
| 95 | Mangroves | Keep transparent unless supported by a naturalness mask. GLWD v2 class 28 supplies the active mangrove layer. |
| 100 | Moss and lichen | Render as tundra only where the Köppen-Geiger class is ET (30) or EF (31); otherwise retain moss/lichen. |

## Runtime class identifiers

The Python preparation module is `Tools/geodata/regnaris_geodata/natural_landcover.py`. It maps the source IDs to compact one-byte runtime IDs:

| Runtime ID | Class |
|---:|---|
| 0 | NoData or excluded |
| 1 | Forest |
| 2 | Shrubland |
| 3 | Grassland |
| 4 | Bare ground |
| 5 | Snow / ice |
| 6 | Natural water |
| 7 | Wetland |
| 8 | Mangrove |
| 9 | Moss / lichen |
| 10 | Tundra |

The mapping function blocks tree cover unless both an unmanaged forest mask (forest-management class 11) and a zero-human-modification mask (GHM v3 score exactly 0.0) are supplied. It blocks shrubland, grassland, and mangrove unless a naturalness mask is supplied. It blocks bare ground unless a natural geology or landform mask is supplied. It blocks permanent water unless a natural hydrography mask or HydroRIVERS geometry is supplied. Wetlands require a separate natural wetland inventory. WorldCover class 70 is observed snow/ice; an optional climate mask can filter it, and elevation alone must never create snow. Moss and lichen become tundra only when the independent Köppen-Geiger raster reports polar tundra (ET, class 30) or frost (EF, class 31). It always blocks cropland and built-up classes. Unit tests cover these rules. The downloader, tile generator, manifest validator, and Unity runtime loader are implemented. The full global output still requires a successful data build and Unity render validation.

## Strict content rules

- Cropland and built-up classes are always removed from rendered output.
- Unknown, invalid, and excluded classes map to NoData. They must not be assigned a natural biome by guesswork.
- Tree cover does not prove that a forest is natural. Plantations must not be silently presented as natural forest.
- A land-cover class is not a complete biome model. Climate, elevation, moisture, and regional ecology must inform the final biome mapping.
- Permanent water is not accepted as a natural lake or river until it is checked against natural hydrography.
- WorldCover class 70 is an observed snow/ice class from 2021. It can include seasonal snow. An optional climate mask can filter it. Elevation alone must never create snow.
- WorldCover 2021 does not provide complete coverage of Antarctica and is limited in the far north. Preserve those coverage gaps as NoData.
- Keep source year, product version, license, attribution, CRS, tile identity, checksums, class mapping, resampling method, and NoData policy in every derived dataset manifest.

## Runtime target

The runtime layer must be a compact categorical pyramid aligned to the RGHT terrain XYZ tile scheme. Use nearest-neighbour or class-area aggregation. Never use bilinear or cubic interpolation on class identifiers.

The preparation module uses one-byte categorical class IDs. The current runtime package uses transparent RGBA PNG tiles so the shader can sample the natural layer directly. The data generator must:
1. verify the WorldCover source manifest and tile checksums;
2. preserve the 11 source class values until policy filtering;
3. map excluded or unverified classes to NoData;
4. align categorical samples to terrain tile edges;
5. generate each zoom from source data, not from already resampled lower zooms where that would accumulate class drift;
6. write a source and processing manifest with attribution and license;
7. validate class values, NoData coverage, tile-edge agreement, and package size.

Do not mark vegetation or biome rendering complete until a derived dataset has passed these checks and has been visually tested in Unity.

## Implemented tile-generation pipeline

The first production preparation stage is implemented in `Tools/geodata/generate_natural_tiles.py`.

Example:

```bash
python Tools/geodata/generate_natural_tiles.py \
  --worldcover /data/worldcover-tiles \
  --naturalness /data/natural-vegetation-mask \
  --hydrography /data/natural-water-mask \
  --snow-mask /data/snow-ice-mask \
  --output BuildData/NaturalLandCover \
  --zoom-min 0 --zoom-max 6 --resolution 257
```

All input masks are optional at the command level, but their absence is conservative: the corresponding vegetation, bare-ground, water, and wetland classes remain transparent. Tundra also remains unclassified unless both observed moss/lichen cover and polar climate evidence are present. Observed WorldCover snow/ice remains available unless a climate mask filters it. The tool does not guess a mask. Cropland, built-up, unknown, and unverified classes remain transparent.

Output uses PNG RGBA tiles with the same Web Mercator XYZ bounds as terrain. Alpha zero means NoData or excluded. Class colours and source attribution are recorded in the manifest. Categorical data uses nearest-neighbour reprojection only. Every tile has a SHA-256 checksum and class counts.

The pipeline downloads or streams its licensed sources, creates and validates RGBA PNG tiles, and records provenance. Unity loads each matching mask tile through the natural-land-cover loader and applies it with a per-renderer property block. Unity compilation, shader validation, and visual review are still release gates.

## Unmanaged forest source candidate

A forest-management mask is now supported by the generator. The selected candidate is the *Global Forest Management Type Map at 10 m Resolution for 2020* (v1), published as two GeoTIFF records:

- Part 1 covers the Americas: DOI `10.5281/zenodo.20396569`.
- Part 2 covers Europe, Asia, Africa, Australia, and Oceania: DOI `10.5281/zenodo.20426234`.
- License: CC BY 4.0.
- The records describe the product as experimental and report 10 m spatial resolution.
- Only class 11, naturally regenerating forest with no visible signs of management, is accepted as a forest mask.
- Class 20 and all planted forest, plantation, rubber, oil-palm, tree-crop, agroforestry, and other-tree classes are excluded from the forest mask.

The source files are large (17.1 GB and 35.4 GB). They are processing inputs, not mobile assets. Do not copy them into the game package. Use them to produce a compact binary mask aligned to the WorldCover tiles. Keep the two source records' metadata, attribution, and checksums with the derived data. The source is experimental, so visual and regional validation is still required.

Generator option:

```bash
--forest-management /path/to/forest-management-2020.tif
```

The generator reads class 11 as the unmanaged forest mask. It does not infer a forest where this evidence is missing.

The generator builds temporary lazy GDAL VRT mosaics from the source GeoTIFFs and indexes source bounds once. For each output tile, it writes a tile-local WorldCover VRT containing only COGs whose geographic bounds intersect that tile; the global 2,651-source VRT is never sent directly through the tile warp. The spatial index is cached for the duration of the build. Zoom levels 0 through 3 use the verified GLWD overview because their 257-pixel output cannot resolve the 10 m WorldCover source; WorldCover detail begins at zoom 4. Remote HTTP requests use bounded retry and timeout settings. All rasters in one source group must use the same CRS, uint8 type, pixel size, north-up orientation, and NoData value. Source origins must align to the pixel grid. The temporary VRT files are deleted after the build.

The WorldCover source downloader also supports remote-only manifests. It records public S3 COG URLs, object sizes, and ETags without downloading the 117 GB source collection. The generator resolves those URLs through GDAL `/vsicurl/` and uses HTTP range reads with COG overviews. Derived RGBA tiles remain local and are verified by SHA-256. The GitHub Actions natural-data job combines this path with the unmanaged-forest mask, GLWD v2, and the indexed HydroRIVERS geodatabase.

Every generated natural dataset copies its source manifests into `source-manifests/` and records their SHA-256 hashes in `sourceManifests`. The output validator checks each copied manifest. This preserves the remote COG URLs, S3 ETags, source archive hash, source licence, and source attribution with the generated tiles.

## Natural forest evidence

The generator accepts only ESA WorldCover tree-cover pixels (class 10) that overlap class 11 in the Global Forest Management Type Map at 100 m for 2020 and have a GHM v3 all-threats score of exactly 0.0. Class 11 means naturally regenerating forest without visible signs of management, including primary forest. All managed, planted, plantation, rubber, oil-palm, tree-crop, agroforestry, and other-tree classes are excluded. The source is experimental and licensed CC BY 4.0. Its source manifest and checksum are preserved in each generated natural-world artifact. The 2.1 GB source raster is not packaged with the game.

## GLWD v2 natural water and wetland layer

The natural-world pipeline uses the GLWD v2 main-class grid at 15 arc-seconds (about 500 m at the equator), with coverage from 56° S to 84° N. It is licensed CC BY 4.0. The pipeline accepts natural freshwater lakes (class 01), saline lakes (02), large rivers (04), large estuarine rivers (05), and small streams (07). It accepts wetland classes 08-27 and 29-31, plus mangroves (28). It excludes reservoirs (03), uncertain other permanent waterbodies (06), salt pans (32) pending natural-only validation, and rice paddies (33). Antarctica is not covered by this source.

The downloader queries the public Figshare API for the combined-class GeoTIFF archive, verifies the archive and extracted main-class raster, and writes a source manifest. The generator converts the selected GLWD classes into natural water, wetland, and mangrove texture classes. The original source archive and raster are not included in the Android package. Only derived RGBA tiles and source provenance are packaged.

HydroRIVERS is never accepted without a GLWD v2 mask. River pixels are suppressed wherever GLWD identifies reservoirs (03), uncertain permanent waterbodies (06), salt pans (32), or rice paddies (33). This prevents river lines from restoring excluded human-made or uncertain water classes.

HydroRIVERS is filtered by Strahler stream order to match map scale: order 6 and above at zoom 4, order 5 and above at zoom 5, and order 4 and above at zoom 6. This reduces dense sub-pixel streams and keeps the global overlay readable.

## Köppen-Geiger climate evidence for tundra

The natural-world pipeline can use the global 1 km Köppen-Geiger climate classification for 1991-2020 (Beck et al., 2023). The Stanford Natural Capital Alliance copy is a Cloud-Optimized GeoTIFF with internal overviews. It is licensed CC BY 4.0. The source classification uses integer IDs 1-31. Class 30 is ET (polar tundra) and class 31 is EF (polar frost).

The generator accepts this source with `--climate`. It maps WorldCover class 100 (moss and lichen) to the REGNARIS tundra class only where the climate class is 30 or 31. Other moss/lichen pixels remain class 9. The climate layer does not turn all cold or high-altitude land into tundra. It does not create snow, ice, desert, or vegetation where the land-cover evidence is absent.

Source: Beck, H.E., McVicar, T.R., Vergopolan, N., Berg, A., Lutsko, N.J., Dufour, A., Zeng, Z., Jiang, X., van Dijk, A.I.J.M., and Miralles, D.G. (2023). High-resolution (1 km) Köppen-Geiger maps for 1901-2099 based on constrained CMIP6 projections. *Scientific Data*, 10, 724. DOI: https://doi.org/10.1038/s41597-023-02549-6.

The global COG used by CI is:
`https://data.naturalcapitalalliance.stanford.edu/download/global/koppen_geiger_climatezones/koppen_geiger_climatezones_1991_2020_1km.tif`


### Köppen-Geiger climate classification

The natural-world build creates a provenance manifest for the 1991-2020 global Köppen-Geiger 1 km map. The generator reads the Stanford/NatCap Cloud-Optimized GeoTIFF through GDAL range requests. The source is licensed CC BY 4.0 and is attributed to Beck et al. (2023), DOI 10.1038/s41597-023-02549-6. Climate classes are used only to refine observed moss/lichen into polar tundra and observed bare ground into arid desert when the GHM v3 human-modification score is exactly zero. Climate alone does not create vegetation, snow, or landforms.
