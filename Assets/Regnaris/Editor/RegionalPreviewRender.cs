using System;
using System.Collections.Generic;
using System.IO;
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
    /// Renders real NOAA-derived RGHT tiles through the project's Unity terrain
    /// mesh builder and hybrid perspective camera. This is not a procedural mock.
    /// </summary>
    public static class RegionalPreviewRender
    {
        private const int PreviewZoom = 6;
        private const int ImageWidth = 1600;
        private const int ImageHeight = 900;
        private const float PreviewVerticalExaggeration = 3f;

        private static readonly (string Name, double Latitude, double Longitude)[] Regions =
        {
            ("Alps_Central_Europe", 46.5d, 9.0d),
            ("Greece_Aegean_Anatolia", 38.2d, 23.0d),
            ("Caucasus", 42.2d, 44.0d)
        };

        public static void Render()
        {
            // The terrain shader is authored for URP. A fresh CI checkout does
            // not have a pipeline asset assigned until project setup runs;
            // without this, Unity falls back to the Built-in renderer and the
            // URP-only terrain shader produces no visible pixels.
            RegnarisProjectSetup.ConfigureUrpForMobile();
            CiBuild.GenerateStartupScene();

            if (GraphicsSettings.currentRenderPipeline == null)
                throw new InvalidOperationException("URP was not activated; refusing to render with the Built-in pipeline.");

            // GameCI runs the Editor inside its build container and does not
            // consistently forward arbitrary workflow environment variables.
            // Keep the data and output paths inside the Unity project so the
            // renderer remains deterministic across runner/container boundaries.
            // Resolve both folders from the Unity project working directory.
            // CI containers mount the project below the runner workspace, so
            // host-side absolute paths passed through environment variables can
            // point outside the mounted project and silently select stale data.
            string projectRoot = Directory.GetCurrentDirectory();
            string dataRoot = Path.GetFullPath(Path.Combine(projectRoot, "BuildData", "WorldData"));
            string outputRoot = Path.GetFullPath(Path.Combine(projectRoot, "BuildData", "Previews"));

            if (SystemInfo.graphicsDeviceType == GraphicsDeviceType.Null)
                throw new InvalidOperationException("Unity has no graphics device; perspective screenshots cannot be rendered.");

            string manifestPath = Path.Combine(dataRoot, "world-terrain.json");
            if (!File.Exists(manifestPath))
                throw new FileNotFoundException("Regional terrain manifest was not found.", manifestPath);

            WorldTerrainManifest manifest = JsonUtility.FromJson<WorldTerrainManifest>(
                File.ReadAllText(manifestPath));
            if (manifest == null || manifest.tiles == null || manifest.tiles.Length == 0)
                throw new InvalidDataException("Regional terrain manifest contains no tiles.");
            if (Array.IndexOf(manifest.availableZooms, PreviewZoom) < 0)
                throw new InvalidDataException("Regional dataset does not contain preview zoom " + PreviewZoom + ".");

            var records = new Dictionary<TileKey, WorldTerrainManifestTile>();
            foreach (WorldTerrainManifestTile record in manifest.tiles)
                records[new TileKey(record.z, record.x, record.y)] = record;

            Material terrainMaterial = AssetDatabase.LoadAssetAtPath<Material>(
                "Assets/Regnaris/Settings/REGNARIS_WorldTerrain.mat");
            Material waterMaterial = AssetDatabase.LoadAssetAtPath<Material>(
                "Assets/Regnaris/Settings/REGNARIS_WorldWater.mat");
            if (terrainMaterial == null)
                throw new InvalidOperationException("REGNARIS world terrain material is missing.");

            // Blender has already converted the real RGHT center tiles into FBX
            // assets under Assets/. Force synchronous import before loading meshes.
            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
            Directory.CreateDirectory(outputRoot);
            int completed = 0;
            foreach (var region in Regions)
            {
                RenderRegion(region.Name, region.Latitude, region.Longitude,
                    dataRoot, outputRoot, records, terrainMaterial, waterMaterial);
                completed++;
                Debug.Log("REGNARIS regional preview rendered: " + region.Name);
            }

            File.WriteAllText(
                Path.Combine(outputRoot, "preview-report.txt"),
                "Source: NOAA ETOPO 2022 15 Arc-Second, EGM2008, CC0 1.0\n" +
                "Tile format: RGHT, zoom " + PreviewZoom + ", " + manifest.tileResolution + "x" + manifest.tileResolution + "\n" +
                "Renderer: Blender RGHT-to-FBX center mesh + Unity Burst RGHT neighbouring meshes + HybridProjectionCamera (perspective blend 1.0)\n" +
                "Vertical exaggeration: " + PreviewVerticalExaggeration + "x (Mercator-corrected)\n" +
                "Graphics device: " + SystemInfo.graphicsDeviceType + " / " + SystemInfo.graphicsDeviceName + "\n" +
                "Rendered regions: " + completed + "\n");
            AssetDatabase.Refresh();
        }


        private static Mesh LoadBlenderTerrainMesh(string regionName, float expectedTileSize)
        {
            string assetPath =
                "Assets/Regnaris/Generated/BlenderTerrain/REGNARIS_Blender_" +
                regionName + ".fbx";
            ModelImporter importer = AssetImporter.GetAtPath(assetPath) as ModelImporter;
            if (importer == null)
                throw new InvalidDataException(
                    "Blender FBX does not have a Unity ModelImporter: " + assetPath);

            // Blender FBX coordinates are authored in metres, but the FBX
            // centimetre unit metadata is imported by Unity at 0.01 by default.
            // Set the import scale explicitly so one projected metre is one
            // Unity world unit, then reload the reimported model.
            if (Mathf.Abs(importer.globalScale - 100f) > 0.001f)
            {
                importer.globalScale = 100f;
                importer.SaveAndReimport();
            }

            GameObject model = AssetDatabase.LoadAssetAtPath<GameObject>(assetPath);
            if (model == null)
                throw new FileNotFoundException(
                    "Blender-generated Unity terrain FBX was not imported: " + assetPath);

            MeshFilter filter = model.GetComponentInChildren<MeshFilter>(true);
            if (filter == null || filter.sharedMesh == null)
                throw new InvalidDataException(
                    "Blender FBX contains no Unity mesh: " + assetPath);

            // Blender stores its native scene Z-up. FBX import preserves the
            // source vertex basis in the mesh data, so bake the axis swap here:
            // Blender (east, north, elevation) -> Unity (east, elevation, north).
            // Reverse winding because swapping Y/Z changes handedness.
            Mesh mesh = UnityEngine.Object.Instantiate(filter.sharedMesh);
            mesh.name = filter.sharedMesh.name + " (REGNARIS Unity axes)";
            Vector3[] vertices = mesh.vertices;
            for (int i = 0; i < vertices.Length; i++)
                vertices[i] = new Vector3(vertices[i].x, vertices[i].z, vertices[i].y);
            mesh.vertices = vertices;

            int[] triangles = mesh.triangles;
            for (int i = 0; i < triangles.Length; i += 3)
            {
                int swap = triangles[i + 1];
                triangles[i + 1] = triangles[i + 2];
                triangles[i + 2] = swap;
            }
            mesh.triangles = triangles;
            mesh.RecalculateNormals();
            mesh.RecalculateBounds();

            Bounds bounds = mesh.bounds;
            float tolerance = expectedTileSize * 0.02f;
            if (Mathf.Abs(bounds.size.x - expectedTileSize) > tolerance ||
                Mathf.Abs(bounds.size.z - expectedTileSize) > tolerance)
                throw new InvalidDataException(
                    "Blender FBX footprint does not match the RGHT tile: " +
                    assetPath + " bounds=" + bounds.size +
                    " expected=" + expectedTileSize);

            if (bounds.size.y < 0.01f || mesh.vertexCount < 10000)
                throw new InvalidDataException(
                    "Blender FBX is flat or under-resolved: " + assetPath);

            Debug.Log(
                "REGNARIS Blender FBX loaded " + regionName +
                ": vertices=" + mesh.vertexCount +
                ", bounds=" + bounds.size);
            return mesh;
        }


        private static void RenderRegion(
            string name,
            double latitude,
            double longitude,
            string dataRoot,
            string outputRoot,
            Dictionary<TileKey, WorldTerrainManifestTile> records,
            Material terrainMaterial,
            Material waterMaterial)
        {
            var coordinate = new GeoCoordinate(latitude, longitude);
            ProjectedCoordinate projectedCenter = WebMercatorProjection.Project(coordinate);
            TileKey center = TileKey.FromCoordinate(coordinate, PreviewZoom);
            ProjectedBounds centerBounds = center.GetProjectedBounds();
            float tileSize = (float)centerBounds.Width;
            var focus = new Vector3(0f, 0f, 0f);
            var previewFrame = new LocalWorldFrame(projectedCenter);

            var root = new GameObject("REGNARIS Preview " + name);
            var cameraObject = new GameObject("REGNARIS Preview Camera");
            cameraObject.tag = "MainCamera";
            Camera camera = cameraObject.AddComponent<Camera>();
            camera.clearFlags = CameraClearFlags.SolidColor;
            camera.backgroundColor = new Color(0.055f, 0.075f, 0.105f, 1f);
            camera.fieldOfView = 48f;
            camera.aspect = (float)ImageWidth / ImageHeight;
            HybridProjectionCamera hybrid = cameraObject.AddComponent<HybridProjectionCamera>();
            hybrid.TerrainReliefCeiling = 9000f * PreviewVerticalExaggeration * 2f;
            hybrid.Configure(focus, 1f, 22000000f, tileSize * 0.30f);

            var lightObject = new GameObject("REGNARIS Preview Key Light");
            Light keyLight = lightObject.AddComponent<Light>();
            keyLight.type = LightType.Directional;
            keyLight.intensity = 1.15f;
            keyLight.shadows = LightShadows.Soft;
            lightObject.transform.rotation = Quaternion.Euler(48f, -32f, 0f);
            RenderSettings.ambientLight = new Color(0.48f, 0.50f, 0.54f);

            var meshObjects = new List<GameObject>();
            var ownedMeshes = new List<Mesh>();
            try
            {
                for (int dy = -1; dy <= 1; dy++)
                {
                    int y = center.Y + dy;
                    if (y < 0 || y >= (1 << PreviewZoom))
                        continue;

                    for (int dx = -1; dx <= 1; dx++)
                    {
                        int x = center.X + dx;
                        if (x < 0 || x >= (1 << PreviewZoom))
                            continue;

                        var key = new TileKey(PreviewZoom, x, y);
                        if (!records.TryGetValue(key, out WorldTerrainManifestTile record))
                            continue;

                        ProjectedBounds bounds = key.GetProjectedBounds();
                        var localOrigin = new Vector3(
                            (float)(bounds.West - projectedCenter.Easting),
                            0f,
                            (float)(bounds.South - projectedCenter.Northing));

                        Mesh mesh;
                        if (key.X == center.X && key.Y == center.Y)
                        {
                            // The center tile is exported by Blender from this exact
                            // verified RGHT tile and imported as a native Unity FBX mesh.
                            mesh = LoadBlenderTerrainMesh(name, (float)bounds.Width);
                        }
                        else
                        {
                            string tilePath = Path.GetFullPath(Path.Combine(dataRoot, record.path));
                            RuntimeHeightTileData data = HeightTileFileReader.Load(tilePath);
                            mesh = TerrainTileMeshFactory.Build(
                                data, key, previewFrame, PreviewVerticalExaggeration, true);
                        }
                        ownedMeshes.Add(mesh);
                        var tileObject = new GameObject("Terrain " + key);
                        tileObject.transform.SetParent(root.transform, false);
                        tileObject.AddComponent<MeshFilter>().sharedMesh = mesh;
                        tileObject.transform.localPosition = localOrigin;
                        tileObject.AddComponent<MeshRenderer>().sharedMaterial = terrainMaterial;
                        meshObjects.Add(tileObject);
                    }
                }

                if (meshObjects.Count < 4)
                    throw new InvalidDataException(
                        "Only " + meshObjects.Count + " neighbouring tiles were available for " + name + ".");

                if (waterMaterial != null)
                {
                    GameObject water = GameObject.CreatePrimitive(PrimitiveType.Plane);
                    water.name = "REGNARIS Preview Sea";
                    water.transform.SetParent(root.transform, false);
                    water.transform.localPosition = Vector3.zero;
                    water.transform.localScale = new Vector3(
                        tileSize * 0.31f, 1f, tileSize * 0.31f);
                    water.GetComponent<MeshRenderer>().sharedMaterial = waterMaterial;
                    Collider collider = water.GetComponent<Collider>();
                    if (collider != null) UnityEngine.Object.DestroyImmediate(collider);
                }

                var target = new RenderTexture(ImageWidth, ImageHeight, 24, RenderTextureFormat.ARGB32)
                {
                    antiAliasing = 4,
                    name = "REGNARIS " + name + " Render"
                };
                target.Create();
                camera.targetTexture = target;
                if (GraphicsSettings.currentRenderPipeline != null)
                {
                    // Camera.Render() bypasses Scriptable Render Pipelines.
                    // Unity 6 URP/HDRP cameras must be rendered through a request.
                    var request = new RenderPipeline.StandardRequest
                    {
                        destination = target
                    };
                    if (!RenderPipeline.SupportsRenderRequest(camera, request))
                        throw new InvalidOperationException(
                            "The active render pipeline does not support StandardRequest screenshots.");
                    RenderPipeline.SubmitRenderRequest(camera, request);
                }
                else
                {
                    camera.Render();
                }

                RenderTexture previous = RenderTexture.active;
                RenderTexture.active = target;
                var image = new Texture2D(ImageWidth, ImageHeight, TextureFormat.RGB24, false);
                image.ReadPixels(new Rect(0, 0, ImageWidth, ImageHeight), 0, 0);
                image.Apply(false, false);
                RenderTexture.active = previous;

                // Fail the job if the camera only captured its clear color.
                Color32[] pixels = image.GetPixels32();
                Color32 referencePixel = pixels[0];
                int visiblePixelCount = 0;
                for (int i = 1; i < pixels.Length; i++)
                {
                    Color32 pixel = pixels[i];
                    if (Mathf.Abs(pixel.r - referencePixel.r) > 3 ||
                        Mathf.Abs(pixel.g - referencePixel.g) > 3 ||
                        Mathf.Abs(pixel.b - referencePixel.b) > 3)
                        visiblePixelCount++;
                }
                if (visiblePixelCount < (ImageWidth * ImageHeight) / 100)
                    throw new InvalidDataException(
                        "Perspective render is effectively blank for " + name +
                        " (" + visiblePixelCount + " non-background pixels).");

                Debug.Log(
                    "REGNARIS preview diagnostics " + name +
                    ": meshes=" + meshObjects.Count +
                    ", visiblePixels=" + visiblePixelCount +
                    ", near=" + camera.nearClipPlane +
                    ", far=" + camera.farClipPlane +
                    ", cameraPosition=" + camera.transform.position +
                    ", focus=" + focus);

                File.WriteAllBytes(
                    Path.Combine(outputRoot, name + "_perspective.png"),
                    image.EncodeToPNG());

                UnityEngine.Object.DestroyImmediate(image);
                camera.targetTexture = null;
                target.Release();
                UnityEngine.Object.DestroyImmediate(target);
            }
            finally
            {
                foreach (Mesh mesh in ownedMeshes)
                    if (mesh != null) UnityEngine.Object.DestroyImmediate(mesh);
                foreach (GameObject item in meshObjects)
                    if (item != null) UnityEngine.Object.DestroyImmediate(item);
                UnityEngine.Object.DestroyImmediate(root);
                UnityEngine.Object.DestroyImmediate(cameraObject);
                UnityEngine.Object.DestroyImmediate(lightObject);
            }
        }
    }
}
