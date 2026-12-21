using System;
using System.Collections.Generic;
using System.IO;
using Regnaris.CameraSystem;
using Regnaris.Geography;
using Regnaris.Streaming;
using Regnaris.Terrain;
using UnityEditor;
using UnityEngine;
using UnityEngine.Profiling;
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
        private const int PreviewMeshResolution = 257;
        private const float PreviewVerticalExaggeration = 4f;
        private const bool PreviewUseBathymetricWater = true;

        // A single coastal region is the fixed A/B visual anchor. The other
        // regions remain in the Blender preflight but are not re-rendered for
        // every expensive Unity comparison.
        private static readonly (string Name, double Latitude, double Longitude)[] Regions =
        {
            ("Greece_Aegean_Anatolia", 38.2d, 23.0d)
        };

        public static void Render()
        {
            // The terrain shader is authored for URP. A fresh CI checkout does
            // not have a pipeline asset assigned until project setup runs;
            // without this, Unity falls back to the Built-in renderer and the
            // URP-only terrain shader produces no visible pixels.
            RegnarisProjectSetup.ConfigureUrpForMobile();
            CiBuild.GenerateStartupScene();
            Debug.Log("REGNARIS render environment: colorSpace=" + PlayerSettings.colorSpace +
                ", pipeline=" + (GraphicsSettings.currentRenderPipeline != null ? GraphicsSettings.currentRenderPipeline.GetType().FullName : "BuiltIn") +
                ", fog=" + RenderSettings.fog +
                ", ambientMode=" + RenderSettings.ambientMode +
                ", antiAliasing=" + QualitySettings.antiAliasing +
                ", shadowDistance=" + QualitySettings.shadowDistance +
                ", graphicsDevice=" + SystemInfo.graphicsDeviceType + "/" + SystemInfo.graphicsDeviceName +
                ", systemMemoryMB=" + SystemInfo.systemMemorySize +
                ", graphicsMemoryMB=" + SystemInfo.graphicsMemorySize +
                ", processorCount=" + SystemInfo.processorCount);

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
                PreviewUseBathymetricWater
                    ? "Assets/Regnaris/Resources/REGNARIS_BathymetricWater.mat"
                    : "Assets/Regnaris/Settings/REGNARIS_WorldWater.mat");
            if (waterMaterial == null)
            {
                string shaderName = PreviewUseBathymetricWater
                    ? "Regnaris/WorldWaterBathymetric" : "Regnaris/WorldWater";
                Shader waterShader = Shader.Find(shaderName);
                if (waterShader == null)
                    throw new InvalidOperationException("Preview water shader is missing: " + shaderName);
                waterMaterial = new Material(waterShader)
                {
                    name = "REGNARIS Preview Water"
                };
            }
            if (terrainMaterial == null)
                throw new InvalidOperationException("REGNARIS world terrain material is missing.");
            RegnarisProjectSetup.ConfigureCc0TerrainTextures(terrainMaterial);

            // Blender has already converted the real RGHT center tiles into FBX
            // assets under Assets/. Force synchronous import before loading meshes.
            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
            Directory.CreateDirectory(outputRoot);
            int completed = 0;
            foreach (var region in Regions)
            {
                RenderRegion(region.Name, region.Latitude, region.Longitude,
                    dataRoot, outputRoot, records, terrainMaterial, waterMaterial,
                    region.Name == "Greece_Aegean_Anatolia");
                completed++;
                Debug.Log("REGNARIS regional preview rendered: " + region.Name);
            }

            File.WriteAllText(
                Path.Combine(outputRoot, "preview-report.txt"),
                "Source: NOAA ETOPO 2022 15 Arc-Second, EGM2008, CC0 1.0\n" +
                "Tile format: RGHT, zoom " + PreviewZoom + ", " + manifest.tileResolution + "x" + manifest.tileResolution + "\n" +
                "Renderer: Unity Burst RGHT meshes for every tile + runtime shared-edge normal smoothing; Blender FBX imported and checked separately + HybridProjectionCamera (perspective blend 1.0)\n" +
                "Mesh grid: " + PreviewMeshResolution + "x" + PreviewMeshResolution +
                    " sampled from each tile's full-resolution RGHT grid\n" +
                "Vertical exaggeration: " + PreviewVerticalExaggeration + "x (single Mercator correction + local mountain-relief enhancement)\n" +
                "Water: " + (PreviewUseBathymetricWater
                    ? "same-mesh RGHT bathymetry, no plane/Scene Depth"
                    : "legacy plane/Scene Depth") + "\n" +
                "Fixed camera anchors: FAR/MID/NEAR, pitch 45, yaw 32, half-heights 0.62/0.30/0.12 tile widths\n" +
                "Color space: " + PlayerSettings.colorSpace + "; fog=" + RenderSettings.fog + "; ambient=" + RenderSettings.ambientMode + "\n" +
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

            // Unity's ModelImporter on this FBX path preserves the Blender
            // vertex basis (east, north, elevation). Detect that from bounds,
            // then convert to Unity (east, elevation, north). Do not assume the
            // exporter metadata has already baked the axis conversion into the
            // mesh vertices: the CI import bounds are the source of truth.
            Mesh mesh = UnityEngine.Object.Instantiate(filter.sharedMesh);
            mesh.name = filter.sharedMesh.name + " (REGNARIS Unity axes)";
            Bounds sourceBounds = mesh.bounds;
            bool sourceIsZUp =
                Mathf.Abs(sourceBounds.size.x - expectedTileSize) <= expectedTileSize * 0.02f &&
                Mathf.Abs(sourceBounds.size.y - expectedTileSize) <= expectedTileSize * 0.02f &&
                sourceBounds.size.z < expectedTileSize * 0.5f;
            float normalYSum = 0f;
            if (sourceIsZUp)
            {
                Vector3[] vertices = mesh.vertices;
                for (int i = 0; i < vertices.Length; i++)
                    vertices[i] = new Vector3(vertices[i].x, vertices[i].z, vertices[i].y);
                mesh.vertices = vertices;
                mesh.RecalculateNormals();

                // Axis permutation changes handedness. Correct winding only
                // when the measured normals point down in Unity's Y-up space.
                Vector3[] normals = mesh.normals;
                for (int i = 0; i < normals.Length; i++)
                    normalYSum += normals[i].y;
                if (normalYSum < 0f)
                {
                    int[] triangles = mesh.triangles;
                    for (int i = 0; i < triangles.Length; i += 3)
                    {
                        int swap = triangles[i + 1];
                        triangles[i + 1] = triangles[i + 2];
                        triangles[i + 2] = swap;
                    }
                    mesh.triangles = triangles;
                    mesh.RecalculateNormals();
                }
            }

            // Normalize only the mesh's horizontal origin. The local tile
            // transform below then places its southwest corner on the RGHT grid.
            Bounds horizontalBounds = mesh.bounds;
            Vector3[] normalizedVertices = mesh.vertices;
            for (int i = 0; i < normalizedVertices.Length; i++)
                normalizedVertices[i] = new Vector3(
                    normalizedVertices[i].x - horizontalBounds.min.x,
                    normalizedVertices[i].y,
                    normalizedVertices[i].z - horizontalBounds.min.z);
            mesh.vertices = normalizedVertices;
            mesh.RecalculateBounds();
            mesh.RecalculateNormals();
            normalYSum = 0f;
            Vector3[] finalNormals = mesh.normals;
            for (int i = 0; i < finalNormals.Length; i++)
                normalYSum += finalNormals[i].y;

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
            if (Mathf.Abs(bounds.min.x) > tolerance || Mathf.Abs(bounds.min.z) > tolerance ||
                normalYSum <= 0f)
                throw new InvalidDataException(
                    "Blender FBX origin/winding validation failed: " + assetPath +
                    " bounds=" + bounds + " normalYSum=" + normalYSum);

            Debug.Log(
                "REGNARIS Blender FBX loaded " + regionName +
                ": vertices=" + mesh.vertexCount +
                ", bounds=" + bounds.size +
                ", origin=" + bounds.min +
                ", meanNormalY=" + (normalYSum / mesh.vertexCount));
            return mesh;
        }


        private static bool IsReusableTransitionFrame(string path, int width, int height)
        {
            if (!File.Exists(path) || new FileInfo(path).Length < 1024)
                return false;
            byte[] header = new byte[24];
            using (var stream = File.OpenRead(path))
            {
                if (stream.Read(header, 0, header.Length) != header.Length)
                    return false;
            }
            return header[0] == 137 && header[1] == 80 && header[2] == 78 && header[3] == 71 &&
                   header[12] == 73 && header[13] == 72 && header[14] == 68 && header[15] == 82 &&
                   ((header[16] << 24) | (header[17] << 16) | (header[18] << 8) | header[19]) == width &&
                   ((header[20] << 24) | (header[21] << 16) | (header[22] << 8) | header[23]) == height;
        }

        private static void RenderTransitionSequence(
            Camera camera,
            HybridProjectionCamera hybrid,
            string outputRoot,
            string regionName)
        {
            // The start is the fully orthographic/top-down local map state.
            // The end is the fully perspective state used by the game camera.
            const int frameCount = 61;
            const int width = 960;
            const int height = 540;
            const int videoFps = 30;
            const float startZoom = 0.70f;
            const float endZoom = 1.0f;

            string sequenceRoot = Path.Combine(outputRoot, "transition-frames", regionName);
            Directory.CreateDirectory(sequenceRoot);
            string timingPath = Path.Combine(outputRoot, "transition-frame-timing.csv");
            const string captureSignature = "REGNARIS_UNITY_HYBRID_TRANSITION_V2_61F_960x540_0.70_1.00";
            string signaturePath = Path.Combine(outputRoot, "transition-capture.signature");
            if (!File.Exists(signaturePath) || File.ReadAllText(signaturePath).Trim() != captureSignature)
            {
                if (Directory.Exists(sequenceRoot))
                    Directory.Delete(sequenceRoot, true);
                if (File.Exists(timingPath))
                    File.Delete(timingPath);
            }
            File.WriteAllText(signaturePath, captureSignature + Environment.NewLine);
            Directory.CreateDirectory(sequenceRoot);

            var reusableTimingRows = new Dictionary<int, string>();
            if (File.Exists(timingPath))
            {
                string[] previousRows = File.ReadAllLines(timingPath);
                for (int row = 1; row < previousRows.Length; row++)
                {
                    string[] fields = previousRows[row].Split(',');
                    if (fields.Length == 9 &&
                        int.TryParse(fields[0], System.Globalization.NumberStyles.Integer,
                            System.Globalization.CultureInfo.InvariantCulture, out int frameIndex))
                        reusableTimingRows[frameIndex] = previousRows[row];
                }
            }

            var timing = new System.Text.StringBuilder();
            timing.AppendLine("frame,progress,zoom,projection_blend,render_ms,fps,camera_x,camera_y,camera_z");

            var sequenceTarget = new RenderTexture(width, height, 24, RenderTextureFormat.ARGB32)
            {
                antiAliasing = 1,
                name = "REGNARIS 2D-to-3D Transition"
            };
            sequenceTarget.Create();
            RenderTexture previousTarget = camera.targetTexture;
            RenderTexture previousActive = RenderTexture.active;
            float previousAspect = camera.aspect;
            var frame = new Texture2D(width, height, TextureFormat.RGB24, false);
            int resumedFrames = 0;
            int newlyRenderedFrames = 0;
            try
            {
                camera.aspect = (float)width / height;
                camera.targetTexture = sequenceTarget;
                for (int index = 0; index < frameCount; index++)
                {
                    float progress = index / (float)(frameCount - 1);
                    float eased = progress * progress * (3f - 2f * progress);
                    float zoom = Mathf.Lerp(startZoom, endZoom, eased);
                    hybrid.SetZoom(zoom);

                    Matrix4x4 projection = camera.projectionMatrix;
                    for (int element = 0; element < 16; element++)
                    {
                        float value = projection[element];
                        if (float.IsNaN(value) || float.IsInfinity(value))
                            throw new InvalidDataException(
                                "Non-finite camera projection matrix at transition frame " + index);
                    }

                    string framePath = Path.Combine(sequenceRoot, "frame_" + index.ToString("D5") + ".png");
                    if (IsReusableTransitionFrame(framePath, width, height) &&
                        reusableTimingRows.TryGetValue(index, out string cachedRow))
                    {
                        timing.AppendLine(cachedRow);
                        resumedFrames++;
                        File.WriteAllText(timingPath, timing.ToString());
                        continue;
                    }

                    newlyRenderedFrames++;
                    var stopwatch = System.Diagnostics.Stopwatch.StartNew();
                    if (GraphicsSettings.currentRenderPipeline != null)
                    {
                        var request = new RenderPipeline.StandardRequest { destination = sequenceTarget };
                        if (!RenderPipeline.SupportsRenderRequest(camera, request))
                            throw new InvalidOperationException(
                                "URP does not support the transition screenshot request.");
                        RenderPipeline.SubmitRenderRequest(camera, request);
                    }
                    else
                    {
                        camera.Render();
                    }

                    RenderTexture.active = sequenceTarget;
                    frame.ReadPixels(new Rect(0, 0, width, height), 0, 0);
                    frame.Apply(false, false);
                    byte[] png = frame.EncodeToPNG();
                    File.WriteAllBytes(framePath, png);
                    stopwatch.Stop();

                    float milliseconds = Mathf.Max(0.001f, (float)stopwatch.Elapsed.TotalMilliseconds);
                    Vector3 position = camera.transform.position;
                    timing.Append(index).Append(',')
                        .Append(progress.ToString("R", System.Globalization.CultureInfo.InvariantCulture)).Append(',')
                        .Append(zoom.ToString("R", System.Globalization.CultureInfo.InvariantCulture)).Append(',')
                        .Append(hybrid.ProjectionBlend.ToString("R", System.Globalization.CultureInfo.InvariantCulture)).Append(',')
                        .Append(milliseconds.ToString("R", System.Globalization.CultureInfo.InvariantCulture)).Append(',')
                        .Append((1000f / milliseconds).ToString("R", System.Globalization.CultureInfo.InvariantCulture)).Append(',')
                        .Append(position.x.ToString("R", System.Globalization.CultureInfo.InvariantCulture)).Append(',')
                        .Append(position.y.ToString("R", System.Globalization.CultureInfo.InvariantCulture)).Append(',')
                        .Append(position.z.ToString("R", System.Globalization.CultureInfo.InvariantCulture)).AppendLine();

                    // Persist after each frame. On a retained workspace, the next
                    // invocation resumes from valid PNGs instead of rerendering them.
                    File.WriteAllText(timingPath, timing.ToString());
                    if (index % 5 == 0 || index == frameCount - 1)
                        Debug.Log("REGNARIS_TRANSITION_PROGRESS " + index + "/" +
                            (frameCount - 1) + " rendered; " + newlyRenderedFrames +
                            " new, " + resumedFrames + " resumed.");
                }
            }
            finally
            {
                RenderTexture.active = previousActive;
                camera.targetTexture = previousTarget;
                camera.aspect = previousAspect;
                UnityEngine.Object.DestroyImmediate(frame);
                sequenceTarget.Release();
                UnityEngine.Object.DestroyImmediate(sequenceTarget);
            }

            File.WriteAllText(timingPath, timing.ToString());
            Debug.Log(
                "REGNARIS transition PNG sequence rendered: region=" + regionName +
                ", frames=" + frameCount + ", resumed=" + resumedFrames +
                ", newlyRendered=" + newlyRenderedFrames + ", fps=" + videoFps +
                ", startProjectionBlend=0, endProjectionBlend=1, output=" + sequenceRoot);
        }

        private static string BuildTileSeamReport(
            Dictionary<TileKey, Mesh> meshes,
            Dictionary<TileKey, Vector3> origins,
            int resolution)
        {
            float maximumHeightDelta = 0f;
            float maximumHorizontalDelta = 0f;
            int comparedSamples = 0;

            foreach (KeyValuePair<TileKey, Mesh> pair in meshes)
            {
                TileKey key = pair.Key;
                Mesh meshA = pair.Value;
                if (meshA == null || !origins.TryGetValue(key, out Vector3 originA))
                    continue;

                Vector3[] verticesA = meshA.vertices;
                if (verticesA.Length != resolution * resolution)
                    continue;

                TileKey eastKey = new TileKey(key.Zoom, key.X + 1, key.Y);
                if (meshes.TryGetValue(eastKey, out Mesh eastMesh) &&
                    eastMesh != null && origins.TryGetValue(eastKey, out Vector3 eastOrigin))
                {
                    Vector3[] eastVertices = eastMesh.vertices;
                    if (eastVertices.Length == verticesA.Length)
                    {
                        for (int row = 0; row < resolution; row++)
                        {
                            Vector3 a = originA + verticesA[row * resolution + resolution - 1];
                            Vector3 b = eastOrigin + eastVertices[row * resolution];
                            maximumHeightDelta = Mathf.Max(maximumHeightDelta, Mathf.Abs(a.y - b.y));
                            maximumHorizontalDelta = Mathf.Max(maximumHorizontalDelta,
                                Vector2.Distance(new Vector2(a.x, a.z), new Vector2(b.x, b.z)));
                            comparedSamples++;
                        }
                    }
                }

                TileKey southKey = new TileKey(key.Zoom, key.X, key.Y + 1);
                if (meshes.TryGetValue(southKey, out Mesh southMesh) &&
                    southMesh != null && origins.TryGetValue(southKey, out Vector3 southOrigin))
                {
                    Vector3[] southVertices = southMesh.vertices;
                    if (southVertices.Length == verticesA.Length)
                    {
                        int southEdgeA = 0;
                        int northEdgeB = (resolution - 1) * resolution;
                        for (int column = 0; column < resolution; column++)
                        {
                            Vector3 a = originA + verticesA[southEdgeA + column];
                            Vector3 b = southOrigin + southVertices[northEdgeB + column];
                            maximumHeightDelta = Mathf.Max(maximumHeightDelta, Mathf.Abs(a.y - b.y));
                            maximumHorizontalDelta = Mathf.Max(maximumHorizontalDelta,
                                Vector2.Distance(new Vector2(a.x, a.z), new Vector2(b.x, b.z)));
                            comparedSamples++;
                        }
                    }
                }
            }

            return "Shared edge samples: " + comparedSamples +
                   "\nMaximum height mismatch: " +
                   maximumHeightDelta.ToString("F3", System.Globalization.CultureInfo.InvariantCulture) + " m" +
                   "\nMaximum horizontal mismatch: " +
                   maximumHorizontalDelta.ToString("F3", System.Globalization.CultureInfo.InvariantCulture) + " m";
        }

        private static void CaptureFixedCameraAnchor(
            Camera camera,
            HybridProjectionCamera hybrid,
            RenderTexture target,
            string outputRoot,
            string regionName,
            string anchorName,
            float orthographicHalfHeight)
        {
            // Fixed 45-degree camera anchors are shared by every subsequent A/B run.
            hybrid.Configure(Vector3.zero, 1f, 22000000f, orthographicHalfHeight);
            hybrid.CameraPitch = 45f;
            hybrid.CameraYaw = 32f;
            camera.targetTexture = target;
            if (GraphicsSettings.currentRenderPipeline != null)
            {
                var request = new RenderPipeline.StandardRequest { destination = target };
                if (!RenderPipeline.SupportsRenderRequest(camera, request))
                    throw new InvalidOperationException("URP does not support fixed-anchor screenshot requests.");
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
            File.WriteAllBytes(
                Path.Combine(outputRoot, regionName + "_" + anchorName + "_45deg.png"),
                image.EncodeToPNG());
            Debug.Log("REGNARIS fixed camera anchor: region=" + regionName +
                ", anchor=" + anchorName + ", pitch=45, yaw=32, halfHeight=" +
                orthographicHalfHeight.ToString("R", System.Globalization.CultureInfo.InvariantCulture) +
                ", cameraPosition=" + camera.transform.position);
            RenderTexture.active = previous;
            UnityEngine.Object.DestroyImmediate(image);
        }

        private static void RenderRegion(
            string name,
            double latitude,
            double longitude,
            string dataRoot,
            string outputRoot,
            Dictionary<TileKey, WorldTerrainManifestTile> records,
            Material terrainMaterial,
            Material waterMaterial,
            bool captureTransition)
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
            camera.backgroundColor = new Color(0.34f, 0.42f, 0.45f, 1f);
            camera.fieldOfView = 48f;
            camera.aspect = (float)ImageWidth / ImageHeight;
            HybridProjectionCamera hybrid = cameraObject.AddComponent<HybridProjectionCamera>();
            hybrid.TerrainReliefCeiling = 9000f * PreviewVerticalExaggeration * 2f;
            hybrid.Configure(focus, 1f, 22000000f, tileSize * 0.30f);
            hybrid.CameraPitch = 55f;

            var lightObject = new GameObject("REGNARIS Preview Key Light");
            Light keyLight = lightObject.AddComponent<Light>();
            keyLight.type = LightType.Directional;
            keyLight.intensity = 1.20f;
            keyLight.shadows = LightShadows.Soft;
            keyLight.shadowStrength = 0.72f;
            keyLight.shadowResolution = LightShadowResolution.High;
            lightObject.transform.rotation = Quaternion.Euler(48f, -32f, 0f);
            RenderSettings.ambientLight = new Color(0.48f, 0.50f, 0.45f);

            var meshObjects = new List<GameObject>();
            var ownedMeshes = new List<Mesh>();
            var tileMeshes = new Dictionary<TileKey, Mesh>();
            var tileOrigins = new Dictionary<TileKey, Vector3>();
            try
            {
                File.WriteAllText(
                    Path.Combine(outputRoot, name + "_tile-build-metrics.csv"),
                    "zoom,x,y,source_resolution,mesh_resolution,vertices,triangles,schedule_ms,complete_ms,mesh_runtime_bytes,managed_allocated_bytes,gc_heap_delta_bytes,source_height_bytes" + Environment.NewLine);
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
                        string tilePath = Path.GetFullPath(Path.Combine(dataRoot, record.path));
                        RuntimeHeightTileData data = HeightTileFileReader.Load(tilePath);
                        long gcBefore = GC.GetTotalMemory(false);
                        long allocatedBefore = GC.GetAllocatedBytesForCurrentThread();
                        var scheduleWatch = System.Diagnostics.Stopwatch.StartNew();
                        HeightTileMeshBuildRequest buildRequest = TerrainTileMeshFactory.Schedule(
                            data, key, previewFrame, PreviewVerticalExaggeration, 128, PreviewMeshResolution);
                        scheduleWatch.Stop();
                        var completeWatch = System.Diagnostics.Stopwatch.StartNew();
                        Mesh mesh;
                        using (buildRequest)
                            mesh = buildRequest.Complete();
                        completeWatch.Stop();
                        long allocatedBytes = GC.GetAllocatedBytesForCurrentThread() - allocatedBefore;
                        long gcAfter = GC.GetTotalMemory(false);
                        long meshBytes = Profiler.GetRuntimeMemorySizeLong(mesh);
                        long triangleCount = mesh.subMeshCount > 0
                            ? (long)(mesh.GetIndexCount(0) / 3u)
                            : 0L;
                        string tileMetricRow = key.Zoom + "," + key.X + "," + key.Y + "," +
                            data.Width + "," + PreviewMeshResolution + "," + mesh.vertexCount + "," + triangleCount + "," +
                            scheduleWatch.Elapsed.TotalMilliseconds.ToString("R", System.Globalization.CultureInfo.InvariantCulture) + "," +
                            completeWatch.Elapsed.TotalMilliseconds.ToString("R", System.Globalization.CultureInfo.InvariantCulture) + "," +
                            meshBytes + "," + allocatedBytes + "," + (gcAfter - gcBefore) + "," +
                            (long)data.Samples.Length * sizeof(float);
                        File.AppendAllText(
                            Path.Combine(outputRoot, name + "_tile-build-metrics.csv"),
                            tileMetricRow + Environment.NewLine);
                        Debug.Log("REGNARIS_TILE_METRIC " + name + "," + tileMetricRow);

                        if (key.X == center.X && key.Y == center.Y)
                        {
                            // Import the Blender FBX as an independent parity check,
                            // but render the same Burst mesh path used by every runtime tile.
                            Mesh blenderReference = LoadBlenderTerrainMesh(name, (float)bounds.Width);
                            try
                            {
                                float minDelta = Mathf.Abs(blenderReference.bounds.min.y - mesh.bounds.min.y);
                                float maxDelta = Mathf.Abs(blenderReference.bounds.max.y - mesh.bounds.max.y);
                                if (minDelta > 2f || maxDelta > 2f)
                                    Debug.LogWarning(
                                        "REGNARIS Blender/Burst vertical extent differs for " + name +
                                        ": minDelta=" + minDelta + "m, maxDelta=" + maxDelta + "m.");
                            }
                            finally
                            {
                                UnityEngine.Object.DestroyImmediate(blenderReference);
                            }
                        }

                        ownedMeshes.Add(mesh);
                        tileMeshes.Add(key, mesh);
                        tileOrigins.Add(key, localOrigin);
                        var tileObject = new GameObject("Terrain " + key);
                        tileObject.transform.SetParent(root.transform, false);
                        tileObject.AddComponent<MeshFilter>().sharedMesh = mesh;
                        tileObject.transform.localPosition = localOrigin;
                        tileObject.AddComponent<MeshRenderer>().sharedMaterial = terrainMaterial;

                        if (PreviewUseBathymetricWater && waterMaterial != null)
                        {
                            var waterObject = new GameObject("Bathymetric Water " + key);
                            waterObject.transform.SetParent(tileObject.transform, false);
                            waterObject.AddComponent<MeshFilter>().sharedMesh = mesh;
                            MeshRenderer waterRenderer = waterObject.AddComponent<MeshRenderer>();
                            waterRenderer.sharedMaterial = waterMaterial;
                            waterRenderer.shadowCastingMode = ShadowCastingMode.Off;
                            waterRenderer.receiveShadows = false;
                            waterRenderer.lightProbeUsage = LightProbeUsage.Off;
                            waterRenderer.reflectionProbeUsage = ReflectionProbeUsage.Off;
                            var waterBlock = new MaterialPropertyBlock();
                            waterBlock.SetFloat("_VerticalScale", PreviewVerticalExaggeration);
                            Texture2D bathymetry = BathymetricWaterHeightTexture.Create(mesh, PreviewVerticalExaggeration);
                            waterObject.AddComponent<BathymetricWaterHeightTextureOwner>().Set(bathymetry);
                            waterBlock.SetTexture("_HeightMap", bathymetry);
                            waterRenderer.SetPropertyBlock(waterBlock);
                        }
                        meshObjects.Add(tileObject);
                    }
                }

                if (meshObjects.Count < 4)
                    throw new InvalidDataException(
                        "Only " + meshObjects.Count + " neighbouring tiles were available for " + name + ".");

                int previewResolution = 0;
                foreach (Mesh tileMesh in tileMeshes.Values)
                {
                    if (tileMesh != null)
                    {
                        previewResolution = Mathf.RoundToInt(Mathf.Sqrt(tileMesh.vertexCount));
                        break;
                    }
                }
                if (previewResolution < 2)
                    throw new InvalidDataException("Could not determine the regional terrain mesh resolution.");

                string seamReport = BuildTileSeamReport(tileMeshes, tileOrigins, previewResolution);
                File.WriteAllText(Path.Combine(outputRoot, name + "_tile-seam-report.txt"), seamReport);
                Debug.Log("REGNARIS tile seam report " + name + ": " + seamReport);
                TerrainTileStreamingController.SmoothTileMeshEdgesForPreview(
                    tileMeshes, PreviewZoom, previewResolution);

                if (!PreviewUseBathymetricWater && waterMaterial != null)
                {
                    GameObject water = GameObject.CreatePrimitive(PrimitiveType.Plane);
                    water.name = "REGNARIS Preview Legacy Sea";
                    water.transform.SetParent(root.transform, false);
                    water.transform.localPosition = Vector3.zero;
                    water.transform.localScale = new Vector3(
                        tileSize * 0.31f, 1f, tileSize * 0.31f);
                    water.GetComponent<MeshRenderer>().sharedMaterial = waterMaterial;
                    Collider collider = water.GetComponent<Collider>();
                    if (collider != null) UnityEngine.Object.DestroyImmediate(collider);
                }

                long sceneVertices = 0;
                long sceneTriangles = 0;
                long sceneMeshBytes = 0;
                foreach (Mesh measuredMesh in tileMeshes.Values)
                {
                    if (measuredMesh == null) continue;
                    sceneVertices += measuredMesh.vertexCount;
                    if (measuredMesh.subMeshCount > 0)
                        sceneTriangles += measuredMesh.GetIndexCount(0) / 3u;
                    sceneMeshBytes += Profiler.GetRuntimeMemorySizeLong(measuredMesh);
                }
                string sceneMetricReport =
                    "tiles=" + tileMeshes.Count + Environment.NewLine +
                    "vertices=" + sceneVertices + Environment.NewLine +
                    "triangles=" + sceneTriangles + Environment.NewLine +
                    "mesh_runtime_bytes=" + sceneMeshBytes + Environment.NewLine +
                    "color_space=" + PlayerSettings.colorSpace + Environment.NewLine +
                    "fog=" + RenderSettings.fog + Environment.NewLine +
                    "ambient_mode=" + RenderSettings.ambientMode + Environment.NewLine +
                    "anti_aliasing=" + QualitySettings.antiAliasing + Environment.NewLine +
                    "shadow_distance=" + QualitySettings.shadowDistance + Environment.NewLine;
                File.WriteAllText(
                    Path.Combine(outputRoot, name + "_scene-geometry-metrics.txt"),
                    sceneMetricReport);
                Debug.Log("REGNARIS_SCENE_METRICS " + name + ": " +
                    sceneMetricReport.Replace(Environment.NewLine, "; "));

                var target = new RenderTexture(ImageWidth, ImageHeight, 24, RenderTextureFormat.ARGB32)
                {
                    antiAliasing = 4,
                    name = "REGNARIS " + name + " Render"
                };
                target.Create();
                camera.targetTexture = target;
                CaptureFixedCameraAnchor(camera, hybrid, target, outputRoot, name,
                    "FAR", tileSize * 0.62f);
                CaptureFixedCameraAnchor(camera, hybrid, target, outputRoot, name,
                    "MID", tileSize * 0.30f);
                CaptureFixedCameraAnchor(camera, hybrid, target, outputRoot, name,
                    "NEAR", tileSize * 0.12f);
                if (captureTransition)
                    RenderTransitionSequence(camera, hybrid, outputRoot, name);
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
