using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Security.Cryptography;
using Regnaris.CameraSystem;
using Regnaris.Geography;
using Regnaris.Streaming;
using Regnaris.Terrain;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;

namespace Regnaris.Editor
{
    /// <summary>
    /// Captures the complete zoom-1 REGNARIS world from the project's own RGHT
    /// tile format, Burst mesh factory, terrain/water materials and hybrid camera.
    /// No external map renderer or political overlay is involved.
    /// </summary>
    public static class GlobalWorldMapRender
    {
        private const int Zoom = 1;
        private const int Width = 1800;
        private const int Height = 900;
        private const float VerticalScale = 15f;
        private const float WorldUnitScale = 0.001f;

        public static void Render()
        {
            RegnarisProjectSetup.ConfigureUrpForMobile();
            if (GraphicsSettings.currentRenderPipeline == null)
                throw new InvalidOperationException("URP was not activated.");
            if (SystemInfo.graphicsDeviceType == GraphicsDeviceType.Null)
                throw new InvalidOperationException("Unity has no graphics device.");

            string root = Directory.GetCurrentDirectory();
            string dataRoot = Path.Combine(root, "BuildData", "WorldData");
            string outputRoot = Path.Combine(root, "BuildData", "GlobalWorldRenders");
            string manifestPath = Path.Combine(dataRoot, "world-terrain.json");
            if (!File.Exists(manifestPath))
                throw new FileNotFoundException("Global RGHT manifest is missing.", manifestPath);

            WorldTerrainManifest manifest = JsonUtility.FromJson<WorldTerrainManifest>(
                File.ReadAllText(manifestPath));
            if (manifest == null || manifest.tiles == null || manifest.availableZooms == null ||
                Array.IndexOf(manifest.availableZooms, Zoom) < 0)
                throw new InvalidDataException("Global RGHT manifest has no zoom-1 coverage.");

            var records = new Dictionary<TileKey, WorldTerrainManifestTile>();
            foreach (WorldTerrainManifestTile record in manifest.tiles)
            {
                if (record.z == Zoom)
                    records[new TileKey(record.z, record.x, record.y)] = record;
            }

            // The elevation mesh alone cannot provide biomes. Load the project's
            // independently validated natural-land-cover layer and bind each RGBA
            // mask to its matching XYZ terrain tile.
            string naturalRoot = Path.Combine(root, "BuildData", "NaturalLandCover");
            string naturalManifestPath = Path.Combine(naturalRoot, "natural-landcover.json");
            if (!File.Exists(naturalManifestPath))
                throw new FileNotFoundException("Natural land-cover manifest is missing.", naturalManifestPath);
            NaturalLandCoverManifest naturalManifest = JsonUtility.FromJson<NaturalLandCoverManifest>(
                File.ReadAllText(naturalManifestPath));
            if (naturalManifest == null || naturalManifest.tiles == null ||
                naturalManifest.availableZooms == null ||
                Array.IndexOf(naturalManifest.availableZooms, Zoom) < 0)
                throw new InvalidDataException("Natural land-cover manifest has no zoom-1 coverage.");
            var naturalRecords = new Dictionary<TileKey, NaturalLandCoverManifestTile>();
            foreach (NaturalLandCoverManifestTile record in naturalManifest.tiles)
            {
                if (record.z == Zoom)
                    naturalRecords[new TileKey(record.z, record.x, record.y)] = record;
            }
            if (naturalRecords.Count != 4)
                throw new InvalidDataException(
                    "A complete natural zoom-1 overlay requires four tiles; found " + naturalRecords.Count + ".");
            for (int y = 0; y < 2; y++)
                for (int x = 0; x < 2; x++)
                    if (!naturalRecords.ContainsKey(new TileKey(Zoom, x, y)))
                        throw new InvalidDataException(
                            "Natural land-cover coverage is missing tile 1/" + x + "/" + y + ".");
            if (records.Count != 4)
                throw new InvalidDataException(
                    "A complete zoom-1 world requires exactly four RGHT tiles; found " + records.Count + ".");
            for (int y = 0; y < 2; y++)
                for (int x = 0; x < 2; x++)
                    if (!records.ContainsKey(new TileKey(Zoom, x, y)))
                        throw new InvalidDataException("Global RGHT coverage is missing tile 1/" + x + "/" + y + ".");

            // Keep the ocean on URP Lit, but use the actual REGNARIS terrain shader
            // with macro-scale sampling and the same CC0 material maps as the game.
            // This preserves the project's elevation, slope and biome shading while
            // filtering texture detail that would alias at planetary camera distance.
            Shader litShader = Shader.Find("Universal Render Pipeline/Lit");
            if (litShader == null)
                throw new InvalidOperationException("URP Lit shader is unavailable for global capture.");
            Shader terrainShader = Shader.Find("Regnaris/WorldTerrain");
            if (terrainShader == null)
                throw new InvalidOperationException("REGNARIS WorldTerrain shader is unavailable.");
            Material terrainMaterial = new Material(terrainShader)
            {
                name = "REGNARIS Global Terrain Capture Material",
                renderQueue = (int)RenderQueue.Geometry
            };
            terrainMaterial.SetColor("_LowColor", new Color(0.28f, 0.39f, 0.25f, 1f));
            terrainMaterial.SetColor("_HighColor", new Color(0.72f, 0.68f, 0.52f, 1f));
            terrainMaterial.SetColor("_RockColor", new Color(0.48f, 0.46f, 0.40f, 1f));
            // Import the project's CC0 maps first. ConfigureCc0TerrainTextures sets
            // defaults, so global-capture sampling values must be applied afterwards.
            RegnarisProjectSetup.ConfigureCc0TerrainTextures(terrainMaterial);
            if (terrainMaterial.GetTexture("_RockAlbedo") == null ||
                terrainMaterial.GetTexture("_GroundAlbedo") == null)
                throw new InvalidOperationException(
                    "Global capture requires downloaded CC0 rock and ground albedo maps.");
            terrainMaterial.SetFloat("_HeightScale", 0.00018f);
            terrainMaterial.SetFloat("_DetailScale", 0.015f);
            terrainMaterial.SetFloat("_DetailStrength", 0.035f);
            terrainMaterial.SetFloat("_PbrTextureScale", 0.0005f);
            terrainMaterial.SetFloat("_PbrTextureStrength", 0.20f);
            terrainMaterial.SetFloat("_PbrNormalStrength", 0f);
            terrainMaterial.SetFloat("_NaturalMaskStrength", 0.94f);

            Material waterMaterial = new Material(litShader)
            {
                name = "REGNARIS Global Ocean Capture Material",
                renderQueue = (int)RenderQueue.Geometry
            };
            waterMaterial.SetColor("_BaseColor", new Color(0.035f, 0.19f, 0.27f, 1f));
            waterMaterial.SetFloat("_Metallic", 0f);
            waterMaterial.SetFloat("_Smoothness", 0.28f);
            waterMaterial.SetFloat("_Surface", 0f);
            waterMaterial.SetFloat("_ZWrite", 1f);

            var worldFrame = new LocalWorldFrame(new ProjectedCoordinate(0d, 0d));
            var rootObject = new GameObject("REGNARIS Complete Global World");
            // Compress planet-scale coordinates while exaggerating only elevation.
            rootObject.transform.localScale = Vector3.one * WorldUnitScale;
            var ownedMeshes = new List<Mesh>();
            var ownedNaturalMasks = new List<Texture2D>();
            var tileObjects = new List<GameObject>();
            var tileMeshes = new Dictionary<TileKey, Mesh>();
            var cameraObject = new GameObject("REGNARIS Global World Capture Camera");
            cameraObject.tag = "MainCamera";
            Camera camera = cameraObject.AddComponent<Camera>();
            camera.clearFlags = CameraClearFlags.SolidColor;
            camera.backgroundColor = new Color(0.055f, 0.085f, 0.105f, 1f);
            camera.aspect = (float)Width / Height;
            camera.allowHDR = true;
            camera.allowMSAA = true;
            HybridProjectionCamera hybrid = cameraObject.AddComponent<HybridProjectionCamera>();
            float halfWorldMetres = (float)WebMercatorProjection.WorldHalfWidthMetres;
            float halfWorld = halfWorldMetres * WorldUnitScale;
            float halfHeight = halfWorld * 1.035f;
            hybrid.MaximumFarClip = halfWorld * 8f;
            hybrid.TerrainReliefCeiling = 45000f * VerticalScale * WorldUnitScale;

            var lightObject = new GameObject("REGNARIS Global World Key Light");
            Light keyLight = lightObject.AddComponent<Light>();
            keyLight.type = LightType.Directional;
            keyLight.intensity = 1.25f;
            keyLight.shadows = LightShadows.None;
            lightObject.transform.rotation = Quaternion.Euler(48f, -32f, 0f);
            RenderSettings.ambientMode = UnityEngine.Rendering.AmbientMode.Trilight;
            RenderSettings.ambientSkyColor = new Color(0.48f, 0.55f, 0.62f);
            RenderSettings.ambientEquatorColor = new Color(0.34f, 0.37f, 0.31f);
            RenderSettings.ambientGroundColor = new Color(0.16f, 0.18f, 0.16f);

            RenderTexture target = null;
            Texture2D image = null;
            try
            {
                for (int y = 0; y < 2; y++)
                {
                    for (int x = 0; x < 2; x++)
                    {
                        var key = new TileKey(Zoom, x, y);
                        WorldTerrainManifestTile record = records[key];
                        string tilePath = Path.GetFullPath(Path.Combine(dataRoot, record.path));
                        if (!File.Exists(tilePath))
                            throw new FileNotFoundException("Global RGHT tile is missing.", tilePath);
                        RuntimeHeightTileData data = HeightTileFileReader.Load(tilePath);
                        Mesh mesh = TerrainTileMeshFactory.Build(data, key, worldFrame, VerticalScale);
                        ownedMeshes.Add(mesh);

                        var tileObject = new GameObject("REGNARIS Terrain Tile " + key);
                        tileObject.transform.SetParent(rootObject.transform, false);
                        tileObject.transform.localPosition =
                            TerrainTileMeshFactory.GetLocalSouthWest(key, worldFrame);
                        tileObject.AddComponent<MeshFilter>().sharedMesh = mesh;
                        MeshRenderer tileRenderer = tileObject.AddComponent<MeshRenderer>();
                        tileRenderer.sharedMaterial = terrainMaterial;

                        NaturalLandCoverManifestTile naturalRecord = naturalRecords[key];
                        Texture2D naturalMask = LoadNaturalMask(naturalRoot, naturalRecord);
                        ownedNaturalMasks.Add(naturalMask);
                        var properties = new MaterialPropertyBlock();
                        tileRenderer.GetPropertyBlock(properties);
                        properties.SetTexture("_NaturalMask", naturalMask);
                        properties.SetFloat("_NaturalMaskEnabled", 1f);
                        tileRenderer.SetPropertyBlock(properties);

                        tileObjects.Add(tileObject);
                        tileMeshes.Add(key, mesh);
                    }
                }
                TerrainTileStreamingController.SmoothTileMeshEdgesForPreview(tileMeshes, Zoom, manifest.tileResolution);

                // One continuous sea-level surface sits below every positive land elevation.
                GameObject ocean = GameObject.CreatePrimitive(PrimitiveType.Plane);
                ocean.name = "REGNARIS Global Ocean Surface";
                ocean.transform.SetParent(rootObject.transform, false);
                // The ocean is a child of the 0.001-scaled world root. Its local
                // scale must therefore use unscaled projected metres; using halfWorld
                // here applies the world scale twice and shrinks the ocean by 1000x.
                // Unity primitive planes are 10 x 10 units, so this covers the full
                // 2 x half-world Web Mercator footprint after the parent scale.
                ocean.transform.localPosition = new Vector3(0f, 0f, 0f);
                ocean.transform.localScale = new Vector3(
                    halfWorldMetres * 0.2f, 1f, halfWorldMetres * 0.2f);
                ocean.GetComponent<MeshRenderer>().sharedMaterial = waterMaterial;
                Collider oceanCollider = ocean.GetComponent<Collider>();
                if (oceanCollider != null) UnityEngine.Object.DestroyImmediate(oceanCollider);

                target = new RenderTexture(Width, Height, 32, RenderTextureFormat.ARGBHalf)
                {
                    antiAliasing = 4,
                    name = "REGNARIS Complete World Capture"
                };
                target.Create();
                camera.targetTexture = target;
                image = new Texture2D(Width, Height, TextureFormat.RGBA32, true, false);

                var views = new[]
                {
                    ("01_world_3d_northwest.png", 35f, 62f, true),
                    ("02_world_3d_northeast.png", 125f, 56f, true),
                    ("03_world_3d_southeast.png", 215f, 56f, true),
                    ("04_world_3d_southwest.png", 305f, 56f, true),
                    ("05_world_2d_full.png", 0f, 90f, false)
                };

                Directory.CreateDirectory(outputRoot);
                foreach (var view in views)
                {
                    camera.aspect = (float)Width / Height;
                    if (view.Item4)
                    {
                        hybrid.enabled = true;
                        hybrid.Configure(Vector3.zero, 1f, halfHeight, halfHeight);
                        hybrid.CameraYaw = view.Item2;
                        hybrid.CameraPitch = view.Item3;
                    }
                    else
                    {
                        hybrid.enabled = false;
                        camera.ResetProjectionMatrix();
                        camera.orthographic = true;
                        camera.orthographicSize = halfHeight;
                        camera.nearClipPlane = 0.1f;
                        camera.farClipPlane = 200000f;
                        camera.transform.position = new Vector3(0f, 100000f, 0f);
                        camera.transform.rotation = Quaternion.Euler(90f, 0f, 0f);
                    }
                    camera.targetTexture = target;

                    var request = new RenderPipeline.StandardRequest { destination = target };
                    if (!RenderPipeline.SupportsRenderRequest(camera, request))
                        throw new InvalidOperationException("URP does not support global map screenshot requests.");
                    RenderPipeline.SubmitRenderRequest(camera, request);

                    RenderTexture previous = RenderTexture.active;
                    RenderTexture.active = target;
                    image.ReadPixels(new Rect(0, 0, Width, Height), 0, 0);
                    image.Apply(true, false);
                    RenderTexture.active = previous;

                    Color32[] pixels = image.GetPixels32();
                    Color32 first = pixels[0];
                    int changed = 0;
                    for (int i = 1; i < pixels.Length; i++)
                    {
                        Color32 p = pixels[i];
                        if (Mathf.Abs(p.r - first.r) + Mathf.Abs(p.g - first.g) + Mathf.Abs(p.b - first.b) > 8)
                            changed++;
                    }
                    if (changed < Width * Height / 20)
                        throw new InvalidDataException("Global Unity capture is blank or mostly background: " + view.Item1);

                    File.WriteAllBytes(Path.Combine(outputRoot, view.Item1), image.EncodeToPNG());
                    Debug.Log("REGNARIS global Unity view saved: " + view.Item1 + ", changedPixels=" + changed);
                }

                File.WriteAllText(Path.Combine(outputRoot, "render-report.json"),
                    JsonUtility.ToJson(new GlobalRenderReport
                    {
                        renderer = "Unity URP + REGNARIS TerrainTileMeshFactory + HybridProjectionCamera + CC0 PBR + natural land-cover masks",
                        source = "NOAA ETOPO 2022 60 arc-second global DTM converted to RGHT; REGNARIS natural land-cover RGBA tiles",
                        worldTiles = 4,
                        zoom = Zoom,
                        tileResolution = manifest.tileResolution,
                        naturalMaskTiles = naturalRecords.Count,
                        verticalScale = VerticalScale,
                        naturalLandCover = true,
                        cc0Pbr = true,
                        politicalBorders = false,
                        countryLabels = false,
                        images = new[] {
                            "01_world_3d_northwest.png", "02_world_3d_northeast.png",
                            "03_world_3d_southeast.png", "04_world_3d_southwest.png",
                            "05_world_2d_full.png"
                        }
                    }, true) + Environment.NewLine);
                File.WriteAllText(Path.Combine(outputRoot, "README.txt"),
                    "REGNARIS global world map renders\n" +
                    "All five images are direct Unity URP captures of the same four connected RGHT terrain meshes.\n" +
                    "The meshes are built by the project's TerrainTileMeshFactory and viewed through HybridProjectionCamera.\n" +
                    "Each tile uses the project's verified natural land-cover RGBA mask and CC0 PBR surface maps.\n" +
                    "No political borders, country labels, or political overlays are present.\n" +
                    "The world uses the project's Web Mercator tile scheme (latitude clipped to +/-85.0511 degrees).\n");

                string archive = Path.Combine(root, "BuildData", "REGNARIS_Global_Unity_Map_Renders.zip");
                if (File.Exists(archive)) File.Delete(archive);
                ZipFile.CreateFromDirectory(outputRoot, archive, System.IO.Compression.CompressionLevel.Optimal, false);
                using (ZipArchive zip = ZipFile.OpenRead(archive))
                {
                    int pngCount = 0;
                    foreach (ZipArchiveEntry entry in zip.Entries)
                        if (entry.FullName.EndsWith(".png", StringComparison.OrdinalIgnoreCase)) pngCount++;
                    if (pngCount != 5)
                        throw new InvalidDataException("Global Unity ZIP must contain exactly five PNG files.");
                }
                Debug.Log("REGNARIS_GLOBAL_UNITY_RENDER_PASS=1 ZIP=" + archive);
            }
            finally
            {
                if (image != null) UnityEngine.Object.DestroyImmediate(image);
                if (target != null)
                {
                    target.Release();
                    UnityEngine.Object.DestroyImmediate(target);
                }
                foreach (Mesh mesh in ownedMeshes)
                    if (mesh != null) UnityEngine.Object.DestroyImmediate(mesh);
                foreach (Texture2D mask in ownedNaturalMasks)
                    if (mask != null) UnityEngine.Object.DestroyImmediate(mask);
                foreach (GameObject tile in tileObjects)
                    if (tile != null) UnityEngine.Object.DestroyImmediate(tile);
                if (rootObject != null) UnityEngine.Object.DestroyImmediate(rootObject);
                if (cameraObject != null) UnityEngine.Object.DestroyImmediate(cameraObject);
                if (lightObject != null) UnityEngine.Object.DestroyImmediate(lightObject);
                if (terrainMaterial != null) UnityEngine.Object.DestroyImmediate(terrainMaterial);
                if (waterMaterial != null) UnityEngine.Object.DestroyImmediate(waterMaterial);
            }
        }

        private static Texture2D LoadNaturalMask(
            string naturalRoot,
            NaturalLandCoverManifestTile record)
        {
            if (record == null || record.width < 2 || record.height < 2 ||
                string.IsNullOrWhiteSpace(record.path) || string.IsNullOrWhiteSpace(record.checksum))
                throw new InvalidDataException("Natural land-cover tile record is incomplete.");

            string root = Path.GetFullPath(naturalRoot).TrimEnd(Path.DirectorySeparatorChar) +
                          Path.DirectorySeparatorChar;
            string path = Path.GetFullPath(Path.Combine(naturalRoot, record.path));
            if (!path.StartsWith(root, StringComparison.Ordinal))
                throw new InvalidDataException("Natural land-cover tile path escapes its data directory.");

            byte[] bytes = File.ReadAllBytes(path);
            using (SHA256 sha = SHA256.Create())
            {
                string actual = BitConverter.ToString(sha.ComputeHash(bytes))
                    .Replace("-", "").ToLowerInvariant();
                if (!string.Equals(actual, record.checksum, StringComparison.OrdinalIgnoreCase))
                    throw new InvalidDataException("Natural land-cover tile SHA-256 mismatch: " + record.path);
            }

            var texture = new Texture2D(record.width, record.height, TextureFormat.RGBA32, false, true);
            if (!texture.LoadImage(bytes, false))
            {
                UnityEngine.Object.DestroyImmediate(texture);
                throw new InvalidDataException("Natural land-cover PNG could not be decoded: " + record.path);
            }
            texture.name = "REGNARIS Natural Mask " + record.z + "/" + record.x + "/" + record.y;
            texture.wrapMode = TextureWrapMode.Clamp;
            texture.filterMode = FilterMode.Bilinear;
            texture.anisoLevel = 1;
            return texture;
        }

        [Serializable]
        private sealed class GlobalRenderReport
        {
            public string renderer;
            public string source;
            public int worldTiles;
            public int zoom;
            public int tileResolution;
            public int naturalMaskTiles;
            public float verticalScale;
            public bool naturalLandCover;
            public bool cc0Pbr;
            public bool politicalBorders;
            public bool countryLabels;
            public string[] images;
        }
    }
}
