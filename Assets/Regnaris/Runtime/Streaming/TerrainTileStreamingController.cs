using System;
using System.Collections.Generic;
using System.IO;
using System.Security.Cryptography;
using System.Threading.Tasks;
using Regnaris.CameraSystem;
using Regnaris.Geography;
using Regnaris.Streaming;
using UnityEngine;
using UnityEngine.Networking;

namespace Regnaris.Terrain
{
    [Serializable]
    public sealed class WorldTerrainManifest
    {
        public int schemaVersion;
        public string datasetId;
        public string coordinateReferenceSystem;
        public string tileScheme;
        public string tileFormat;
        public int tileFormatVersion;
        public string payloadCompression;
        public string elevationUnit;
        public string verticalDatum;
        public int tileResolution;
        public int[] availableZooms;
        public WorldTerrainManifestTile[] tiles;
    }

    [Serializable]
    public sealed class WorldTerrainManifestTile
    {
        public int z;
        public int x;
        public int y;
        public string path;
        public string checksum;
        public int formatVersion;
        public long sizeBytes;
        public uint crc32;
        public float minimumElevation;
        public float maximumElevation;
    }

    internal sealed class TerrainTileReadResult
    {
        public byte[] Bytes { get; }
        public string Sha256 { get; }

        public TerrainTileReadResult(byte[] bytes, string sha256)
        {
            Bytes = bytes;
            Sha256 = sha256;
        }
    }

    internal readonly struct SharedTerrainVertexKey : IEquatable<SharedTerrainVertexKey>
    {
        public readonly long X;
        public readonly long Y;

        public SharedTerrainVertexKey(long x, long y)
        {
            X = x;
            Y = y;
        }

        public bool Equals(SharedTerrainVertexKey other) => X == other.X && Y == other.Y;
        public override bool Equals(object obj) =>
            obj is SharedTerrainVertexKey other && Equals(other);
        public override int GetHashCode()
        {
            unchecked { return (X.GetHashCode() * 397) ^ Y.GetHashCode(); }
        }
    }

    internal readonly struct SharedTerrainVertexReference
    {
        public readonly TileKey Tile;
        public readonly int VertexIndex;

        public SharedTerrainVertexReference(TileKey tile, int vertexIndex)
        {
            Tile = tile;
            VertexIndex = vertexIndex;
        }
    }

    /// <summary>
    /// Loads a local terrain manifest, reads tile files on worker threads,
    /// verifies SHA-256 and RGHT CRC32, schedules Burst vertex jobs, and swaps
    /// tile sets only after the requested coverage is ready.
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class TerrainTileStreamingController : MonoBehaviour
    {
        private const string WorldOriginProperty = "_RegnarisWorldOrigin";

        [Header("Data")]
        [SerializeField] private string dataDirectoryName = "WorldData";
        [SerializeField] private string manifestFileName = "world-terrain.json";
        [SerializeField] private Transform tileRoot;
        [SerializeField] private Material terrainMaterial;
        [SerializeField] private Material waterMaterialAsset;
        [SerializeField] private Material bathymetricWaterMaterialAsset;
        [SerializeField] private bool useBathymetricWater;

        [Header("Streaming")]
        [SerializeField, Range(1, 8)] private int tileRadius = 1;
        [SerializeField, Range(1, 8)] private int maximumTileRadius = 8;
        [SerializeField, Range(1, 8)] private int maxConcurrentFileReads = 4;
        [SerializeField, Range(9, 256)] private int maxResidentTiles = 96;
        [SerializeField, Range(16, 512)] private int jobBatchSize = 128;
        [SerializeField] private float verticalScale = 4f;
        [SerializeField] private HybridProjectionCamera hybridCamera;
        [SerializeField, Range(0, 30)] private int initialDataZoom = 0;
        [SerializeField, Range(-85, 85)] private float initialLatitude;
        [SerializeField, Range(-180, 180)] private float initialLongitude;
        private Material ownedTerrainMaterial;
        private Material ownedWaterMaterial;
        private GameObject waterSurface;

        private readonly Dictionary<TileKey, WorldTerrainManifestTile> manifestTiles =
            new Dictionary<TileKey, WorldTerrainManifestTile>();
        private readonly HashSet<int> availableZooms = new HashSet<int>();
        private readonly HashSet<TileKey> desiredTiles = new HashSet<TileKey>();
        private readonly List<TileKey> prioritizedDesiredTiles = new List<TileKey>();
        private readonly Dictionary<TileKey, GameObject> residentTiles =
            new Dictionary<TileKey, GameObject>();
        private readonly Dictionary<TileKey, GameObject> stagedTiles =
            new Dictionary<TileKey, GameObject>();
        private readonly Dictionary<TileKey, Task<TerrainTileReadResult>> readTasks =
            new Dictionary<TileKey, Task<TerrainTileReadResult>>();
        private readonly Dictionary<TileKey, HeightTileMeshBuildRequest> buildRequests =
            new Dictionary<TileKey, HeightTileMeshBuildRequest>();
        private readonly Dictionary<TileKey, string> failedTiles =
            new Dictionary<TileKey, string>();
        private readonly Dictionary<TileKey, float> tileLoadStartedAt =
            new Dictionary<TileKey, float>();
        private double totalTileLoadMilliseconds;
        private int completedTileLoadCount;
        private float lastTileLoadMilliseconds;

        private LocalWorldFrame worldFrame;
        private string datasetRoot;
        private bool manifestLoaded;
        private bool hasRequestedView;
        private bool disposed;
        private GeoCoordinate requestedCenter;
        private int requestedZoom;
        private int effectiveZoom;
        private int manifestResolution;
        private int activeZoom = -1;

        public event Action<TileKey, TerrainTileView> TileActivated;
        public event Action<TileKey> TileDeactivated;

        public bool IsManifestLoaded => manifestLoaded;
        public int ResidentTileCount => residentTiles.Count;
        public int PendingReadCount => readTasks.Count;
        public int PendingMeshCount => buildRequests.Count;
        public int CompletedTileLoadCount => completedTileLoadCount;
        public double TotalTileLoadMilliseconds => totalTileLoadMilliseconds;
        public int FailedTileCount => failedTiles.Count;
        public float LastTileLoadMilliseconds => lastTileLoadMilliseconds;
        public float AverageTileLoadMilliseconds =>
            completedTileLoadCount > 0
                ? (float)(totalTileLoadMilliseconds / completedTileLoadCount)
                : 0f;
        public int ActiveZoom => activeZoom;
        public int EffectiveZoom => effectiveZoom;

        public float VerticalScale
        {
            get => verticalScale;
            set
            {
                verticalScale = Mathf.Clamp(value, 0.1f, 8f);
                UpdateCameraReliefCeiling();
            }
        }

        private async void Start()
        {
            try
            {
                await LoadManifestAsync();
                if (disposed)
                    return;

                if (hybridCamera != null && availableZooms.Count > 0)
                {
                    int maximumAvailableZoom = 0;
                    foreach (int zoom in availableZooms)
                        maximumAvailableZoom = Mathf.Max(maximumAvailableZoom, zoom);

                    hybridCamera.ConfigureTileZoomRange(maximumAvailableZoom);
                    hybridCamera.SetZoomForTileLevel(initialDataZoom);
                }
                else if (hybridCamera != null)
                {
                    // An empty bootstrap manifest has no meaningful tile zoom.
                    // Keep the configured global view instead of forcing a local perspective zoom.
                    hybridCamera.SetZoom(0f);
                }

                SetView(
                    new GeoCoordinate(initialLatitude, initialLongitude),
                    initialDataZoom);
            }
            catch (Exception exception)
            {
                Debug.LogError(
                    "REGNARIS: terrain manifest load failed. " + exception.Message,
                    this);
            }
        }

        public void Configure(
            HybridProjectionCamera camera,
            Material material,
            int firstZoom = 0,
            float latitude = 0f,
            float longitude = 0f)
        {
            hybridCamera = camera;
            initialDataZoom = Mathf.Clamp(firstZoom, 0, 30);
            initialLatitude = Mathf.Clamp(latitude, -85f, 85f);
            initialLongitude = Mathf.Clamp(longitude, -180f, 180f);

            if (material != null)
            {
                terrainMaterial = material;
                ownedTerrainMaterial = null;
            }
            else if (terrainMaterial == null)
            {
                Shader shader = Shader.Find("Regnaris/WorldTerrain");
                if (shader == null)
                    shader = Shader.Find("Universal Render Pipeline/Lit");

                if (shader != null)
                {
                    terrainMaterial = new Material(shader)
                    {
                        name = "REGNARIS Streamed Terrain Material"
                    };
                    ownedTerrainMaterial = terrainMaterial;
                }
            }
        }

        private void Awake()
        {
            worldFrame = new LocalWorldFrame(new ProjectedCoordinate(0d, 0d));

            if (tileRoot == null)
            {
                var root = new GameObject("REGNARIS Streamed Terrain");
                root.transform.SetParent(transform, false);
                tileRoot = root.transform;
            }

            CreateWorldWaterSurface();
        }

        private void CreateWorldWaterSurface()
        {
            if (tileRoot == null || waterSurface != null || ownedWaterMaterial != null)
                return;

            Material sourceMaterial = useBathymetricWater
                ? (bathymetricWaterMaterialAsset != null
                    ? bathymetricWaterMaterialAsset
                    : Resources.Load<Material>("REGNARIS_BathymetricWater"))
                : waterMaterialAsset;
            if (sourceMaterial != null)
            {
                ownedWaterMaterial = new Material(sourceMaterial)
                {
                    name = useBathymetricWater
                        ? "REGNARIS Bathymetric Water Material"
                        : "REGNARIS World Water Material"
                };
            }
            else
            {
                string shaderName = useBathymetricWater
                    ? "Regnaris/WorldWaterBathymetric" : "Regnaris/WorldWater";
                Shader shader = Shader.Find(shaderName);
                if (shader == null)
                    return;

                ownedWaterMaterial = new Material(shader)
                {
                    name = useBathymetricWater
                        ? "REGNARIS Bathymetric Water Material"
                        : "REGNARIS World Water Material"
                };
            }

            if (useBathymetricWater)
            {
                Debug.Log("REGNARIS_BATHYMETRIC_WATER=ENABLED; per-tile RGHT elevation, no plane or Scene Depth.");
                return;
            }

            waterSurface = GameObject.CreatePrimitive(PrimitiveType.Plane);
            waterSurface.name = "REGNARIS World Water Surface";
            waterSurface.transform.SetParent(tileRoot, false);
            waterSurface.transform.localPosition = GetWaterSurfaceLocalPosition();

            // Unity's built-in plane is 10 by 10 units.
            // One plane covers the projected world and moves with the local origin.
            float worldSize = (float)(2d * WebMercatorProjection.WorldHalfWidthMetres);
            float planeScale = (worldSize * 2f) / 10f;
            waterSurface.transform.localScale = new Vector3(planeScale, 1f, planeScale);

            Collider collider = waterSurface.GetComponent<Collider>();
            if (collider != null)
                Destroy(collider);

            MeshRenderer renderer = waterSurface.GetComponent<MeshRenderer>();
            renderer.sharedMaterial = ownedWaterMaterial;
            renderer.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            renderer.receiveShadows = false;
            renderer.lightProbeUsage = UnityEngine.Rendering.LightProbeUsage.Off;
            renderer.reflectionProbeUsage = UnityEngine.Rendering.ReflectionProbeUsage.Off;
        }

        private Vector3 GetWaterSurfaceLocalPosition()
        {
            // The plane follows the rebased local camera origin. It is not tied
            // to Greenwich, so it remains under the camera across the whole map.
            return new Vector3(0f, -0.5f, 0f);
        }

        private void Update()
        {
            if (!manifestLoaded || disposed)
                return;

            ProcessCompletedReads();
            ProcessCompletedMeshes();
            StartQueuedReads();
            TryCommitDesiredTileSet();
        }

        public async Task LoadManifestAsync()
        {
            string root = Path.Combine(Application.persistentDataPath, dataDirectoryName);
            string manifestPath = Path.Combine(root, manifestFileName);

            string streamingManifestPath = Path.Combine(
                Application.streamingAssetsPath,
                dataDirectoryName,
                manifestFileName);

            string json;
            if (File.Exists(manifestPath))
            {
                json = await Task.Run(() => File.ReadAllText(manifestPath));
            }
            else
            {
                json = await ReadStreamingTextAssetAsync(streamingManifestPath);
            }

            if (disposed)
                return;

            WorldTerrainManifest manifest =
                JsonUtility.FromJson<WorldTerrainManifest>(json);

            ValidateManifest(manifest);

            manifestTiles.Clear();
            availableZooms.Clear();
            manifestResolution = manifest.tileResolution;

            foreach (int zoom in manifest.availableZooms)
                availableZooms.Add(zoom);

            var tileZooms = new HashSet<int>();
            foreach (WorldTerrainManifestTile record in manifest.tiles)
            {
                if (record == null)
                    throw new InvalidDataException("Terrain manifest contains a null tile record.");

                var key = new TileKey(record.z, record.x, record.y);

                if (!availableZooms.Contains(record.z))
                    throw new InvalidDataException(
                        "Tile zoom is not listed in availableZooms: " + key);

                if (manifestTiles.ContainsKey(key))
                    throw new InvalidDataException(
                        "Duplicate terrain tile in manifest: " + key);

                ValidateRelativeTilePath(record.path);

                string expectedPath =
                    "tiles/" + record.z + "/" + record.x + "/" + record.y + ".rght";

                if (!string.Equals(record.path, expectedPath, StringComparison.Ordinal))
                    throw new InvalidDataException(
                        "Tile path does not match XYZ identity: " + key);

                ValidateSha256(record.checksum, key);
                if (record.formatVersion != HeightTileFileReader.CurrentVersion ||
                    record.sizeBytes < HeightTileFileReader.HeaderSize ||
                    record.crc32 > uint.MaxValue)
                    throw new InvalidDataException("Tile version, size, or CRC metadata is invalid: " + key);

                if (!IsFinite(record.minimumElevation) ||
                    !IsFinite(record.maximumElevation) ||
                    record.minimumElevation > record.maximumElevation)
                {
                    throw new InvalidDataException(
                        "Invalid elevation range for tile " + key);
                }

                manifestTiles.Add(key, record);
                tileZooms.Add(record.z);
            }

            if (!tileZooms.SetEquals(availableZooms))
                throw new InvalidDataException(
                    "Terrain manifest zoom levels must match the zoom levels present in its tiles.");

            datasetRoot = Path.GetFullPath(root);
            manifestLoaded = true;

            if (hybridCamera != null)
            {
                int maximumAvailableZoom = 0;
                foreach (int zoom in availableZooms)
                    maximumAvailableZoom = Mathf.Max(maximumAvailableZoom, zoom);

                hybridCamera.ConfigureTileZoomRange(maximumAvailableZoom);
            }

            if (hasRequestedView)
                RefreshDesiredTiles();
        }

        public void SetView(GeoCoordinate center, int zoom)
        {
            if (zoom < 0 || zoom > 30)
                throw new ArgumentOutOfRangeException(nameof(zoom));

            requestedCenter = center;
            requestedZoom = zoom;
            hasRequestedView = true;

            // Keep active geometry close to the camera. Global projected coordinates
            // stay in double precision; Unity scene transforms use local float values.
            if (worldFrame != null)
            {
                RebaseWorldOrigin(WebMercatorProjection.Project(center));
                if (hybridCamera != null)
                    hybridCamera.SetFocus(Vector3.zero);
            }

            if (manifestLoaded)
                RefreshDesiredTiles();
        }

        public GeoCoordinate GetGeoCoordinateAtLocalPosition(Vector3 localPosition)
        {
            ProjectedCoordinate projected = worldFrame.ToProjected(localPosition);
            return WebMercatorProjection.Unproject(projected);
        }

        public void RefreshViewFromCamera()
        {
            if (hybridCamera == null)
                return;

            GeoCoordinate center =
                GetGeoCoordinateAtLocalPosition(hybridCamera.FocusPoint);
            int zoom = hybridCamera.EstimatedTileZoom;
            SetView(center, zoom);
        }

        public void RebaseWorldOrigin(ProjectedCoordinate newOrigin)
        {
            if (worldFrame == null)
                return;

            ProjectedCoordinate oldOrigin = worldFrame.Origin;
            Vector3 originDelta = new Vector3(
                (float)(newOrigin.Easting - oldOrigin.Easting),
                0f,
                (float)(newOrigin.Northing - oldOrigin.Northing));

            worldFrame.Rebase(newOrigin);
            Shader.SetGlobalVector(
                WorldOriginProperty,
                new Vector4(
                    (float)newOrigin.Easting,
                    (float)newOrigin.Northing,
                    0f,
                    0f));

            foreach (KeyValuePair<TileKey, GameObject> pair in residentTiles)
            {
                if (pair.Value != null)
                {
                    pair.Value.transform.localPosition =
                        TerrainTileMeshFactory.GetLocalSouthWest(pair.Key, worldFrame);
                }
            }

            foreach (KeyValuePair<TileKey, GameObject> pair in stagedTiles)
            {
                if (pair.Value != null)
                {
                    pair.Value.transform.localPosition =
                        TerrainTileMeshFactory.GetLocalSouthWest(pair.Key, worldFrame);
                }
            }

            if (hybridCamera != null)
                hybridCamera.ApplyWorldOriginShift(originDelta);
        }

        public void ConfigureRuntimeBudget(
            int minimumRadius,
            int maximumRadius,
            int concurrentReads,
            int residentTileLimit)
        {
            tileRadius = Mathf.Clamp(minimumRadius, 1, 8);
            maximumTileRadius = Mathf.Clamp(maximumRadius, tileRadius, 8);
            maxConcurrentFileReads = Mathf.Clamp(concurrentReads, 1, 8);
            maxResidentTiles = Mathf.Clamp(residentTileLimit, 9, 256);

            if (manifestLoaded && hasRequestedView)
                RefreshDesiredTiles();
        }

        public void RetryFailedTiles()
        {
            failedTiles.Clear();
            StartQueuedReads();
        }

        public bool TryGetTileFailure(TileKey key, out string message)
        {
            return failedTiles.TryGetValue(key, out message);
        }

        private void RefreshDesiredTiles()
        {
            desiredTiles.Clear();
            prioritizedDesiredTiles.Clear();
            if (!TryResolveAvailableZoom(requestedCenter, requestedZoom, out effectiveZoom))
            {
                ClearActiveTileSet();
                Debug.LogWarning(
                    "REGNARIS: no terrain tile covers the requested map area at any available zoom.",
                    this);
                return;
            }

            TileKey center = TileKey.FromCoordinate(requestedCenter, effectiveZoom);
            int count = 1 << effectiveZoom;
            double tileSpan = WebMercatorProjection.GetTileBounds(
                effectiveZoom,
                center.X,
                center.Y).Width;

            int radiusX = tileRadius;
            int radiusY = tileRadius;

            if (hybridCamera != null && tileSpan > 0d)
            {
                double halfHeight = hybridCamera.CurrentHalfHeight;
                double halfWidth = halfHeight * hybridCamera.CurrentAspect;
                radiusX = Mathf.Clamp(
                    Mathf.Max(tileRadius, (int)Math.Ceiling(halfWidth / tileSpan)),
                    tileRadius,
                    maximumTileRadius);
                radiusY = Mathf.Clamp(
                    Mathf.Max(tileRadius, (int)Math.Ceiling((halfHeight * 1.25d) / tileSpan)),
                    tileRadius,
                    maximumTileRadius);
            }

            for (int offsetY = -radiusY; offsetY <= radiusY; offsetY++)
            {
                int y = center.Y + offsetY;
                if (y < 0 || y >= count)
                    continue;

                for (int offsetX = -radiusX; offsetX <= radiusX; offsetX++)
                {
                    int x = (center.X + offsetX) % count;
                    if (x < 0)
                        x += count;

                    var key = new TileKey(effectiveZoom, x, y);
                    if (manifestTiles.ContainsKey(key) && desiredTiles.Add(key))
                        prioritizedDesiredTiles.Add(key);
                }
            }

            // Failed tile records are only useful while their tiles are in view.
            // Prune old failures so long world traversals do not grow this cache forever.
            var staleFailures = new List<TileKey>();
            foreach (TileKey failedKey in failedTiles.Keys)
            {
                if (!desiredTiles.Contains(failedKey))
                    staleFailures.Add(failedKey);
            }
            foreach (TileKey staleKey in staleFailures)
                failedTiles.Remove(staleKey);

            prioritizedDesiredTiles.Sort((left, right) =>
            {
                int leftX = Math.Abs(left.X - center.X);
                int rightX = Math.Abs(right.X - center.X);
                leftX = Math.Min(leftX, count - leftX);
                rightX = Math.Min(rightX, count - rightX);

                int leftY = Math.Abs(left.Y - center.Y);
                int rightY = Math.Abs(right.Y - center.Y);

                int leftDistance = (leftX * leftX) + (leftY * leftY);
                int rightDistance = (rightX * rightX) + (rightY * rightY);
                return leftDistance.CompareTo(rightDistance);
            });

            if (prioritizedDesiredTiles.Count > maxResidentTiles)
            {
                int overflow = prioritizedDesiredTiles.Count - maxResidentTiles;
                for (int index = prioritizedDesiredTiles.Count - 1;
                     index >= maxResidentTiles;
                     index--)
                {
                    desiredTiles.Remove(prioritizedDesiredTiles[index]);
                }
                prioritizedDesiredTiles.RemoveRange(maxResidentTiles, overflow);
            }

            UpdateCameraReliefCeiling();
        }

        private void UpdateCameraReliefCeiling()
        {
            if (hybridCamera == null) return;
            float highest = 0f;
            foreach (TileKey key in desiredTiles)
            {
                if (!manifestTiles.TryGetValue(key, out WorldTerrainManifestTile record)) continue;
                ProjectedBounds bounds = key.GetProjectedBounds();
                float radians = (float)(bounds.North / WebMercatorProjection.EarthRadiusMetres);
                float mercatorScale = Mathf.Min(12f, (float)Math.Cosh(Mathf.Clamp(radians, -3.1416f, 3.1416f)));
                float top = Mathf.Max(0f, record.maximumElevation) * Mathf.Max(0f, verticalScale) * mercatorScale;
                if (top > highest) highest = top;
            }
            hybridCamera.TerrainReliefCeiling = highest * 1.1f + 50f;
        }

        private void ClearActiveTileSet()
        {
            foreach (GameObject tileObject in stagedTiles.Values)
            {
                if (tileObject != null)
                    Destroy(tileObject);
            }
            stagedTiles.Clear();

            foreach (KeyValuePair<TileKey, GameObject> pair in residentTiles)
            {
                if (pair.Value != null)
                {
                    TileDeactivated?.Invoke(pair.Key);
                    pair.Value.SetActive(false);
                    Destroy(pair.Value);
                }
            }
            residentTiles.Clear();

            failedTiles.Clear();
            tileLoadStartedAt.Clear();
            activeZoom = -1;
            effectiveZoom = -1;
        }

        private bool TryResolveAvailableZoom(
            GeoCoordinate centerCoordinate,
            int requested,
            out int resolvedZoom)
        {
            resolvedZoom = -1;
            int bestDistance = int.MaxValue;
            int searchRadius = Mathf.Min(tileRadius, 2);

            // A zoom level is useful only when the current area has source data.
            // Test the requested centre and nearby XYZ cells before selecting it.
            foreach (int candidateZoom in availableZooms)
            {
                int distance = Math.Abs(candidateZoom - requested);
                if (distance > bestDistance)
                    continue;

                TileKey center = TileKey.FromCoordinate(centerCoordinate, candidateZoom);
                int count = 1 << candidateZoom;
                bool hasLocalCoverage = false;

                for (int offsetY = -searchRadius; offsetY <= searchRadius && !hasLocalCoverage; offsetY++)
                {
                    int y = center.Y + offsetY;
                    if (y < 0 || y >= count)
                        continue;

                    for (int offsetX = -searchRadius; offsetX <= searchRadius; offsetX++)
                    {
                        int x = (center.X + offsetX) % count;
                        if (x < 0)
                            x += count;

                        if (manifestTiles.ContainsKey(new TileKey(candidateZoom, x, y)))
                        {
                            hasLocalCoverage = true;
                            break;
                        }
                    }
                }

                if (!hasLocalCoverage)
                    continue;

                if (distance < bestDistance ||
                    (distance == bestDistance && (resolvedZoom < 0 || candidateZoom > resolvedZoom)))
                {
                    bestDistance = distance;
                    resolvedZoom = candidateZoom;
                }
            }

            return resolvedZoom >= 0;
        }

        private void StartQueuedReads()
        {
            if (desiredTiles.Count > maxResidentTiles)
                return;

            foreach (TileKey key in prioritizedDesiredTiles)
            {
                if (residentTiles.ContainsKey(key) ||
                    stagedTiles.ContainsKey(key) ||
                    readTasks.ContainsKey(key) ||
                    buildRequests.ContainsKey(key) ||
                    failedTiles.ContainsKey(key))
                {
                    continue;
                }

                if (readTasks.Count >= maxConcurrentFileReads)
                    break;

                try
                {
                    WorldTerrainManifestTile record = manifestTiles[key];
                    string filePath = GetSafeTilePath(record.path);

                    long maximumFileBytes =
                        (long)manifestResolution * manifestResolution * sizeof(float) +
                        HeightTileFileReader.HeaderSize + (1024L * 1024L);

                    tileLoadStartedAt[key] = Time.realtimeSinceStartup;
                    readTasks.Add(
                        key,
                        ReadTileAsync(filePath, record.path, maximumFileBytes));
                }
                catch (Exception exception)
                {
                    failedTiles[key] = exception.Message;
                }
            }
        }

        private async Task<TerrainTileReadResult> ReadTileAsync(
            string localPath,
            string relativePath,
            long maximumFileBytes)
        {
            if (File.Exists(localPath))
                return await Task.Run(() => ReadTileAndHash(localPath, maximumFileBytes));

            string streamingPath = Path.Combine(
                Application.streamingAssetsPath,
                dataDirectoryName,
                relativePath.Replace('/', Path.DirectorySeparatorChar))
                .Replace('\\', '/');

            using (UnityWebRequest request = UnityWebRequest.Get(streamingPath))
            {
                await AwaitWebRequestAsync(request);
                if (request.result != UnityWebRequest.Result.Success)
                {
                    throw new IOException(
                        "Could not read packaged terrain tile " + relativePath +
                        ": " + request.error);
                }

                byte[] bytes = request.downloadHandler.data;
                return await Task.Run(() =>
                    HashTileBytes(bytes, maximumFileBytes, relativePath));
            }
        }

        private async Task<string> ReadStreamingTextAssetAsync(string path)
        {
            if (File.Exists(path))
                return await Task.Run(() => File.ReadAllText(path));

            using (UnityWebRequest request = UnityWebRequest.Get(path.Replace('\\', '/')))
            {
                await AwaitWebRequestAsync(request);
                if (request.result != UnityWebRequest.Result.Success)
                {
                    throw new FileNotFoundException(
                        "Terrain manifest was not found in persistent data or StreamingAssets.",
                        path);
                }

                return request.downloadHandler.text;
            }
        }

        private static Task AwaitWebRequestAsync(UnityWebRequest request)
        {
            var completion = new TaskCompletionSource<bool>();
            UnityWebRequestAsyncOperation operation = request.SendWebRequest();
            if (operation.isDone)
                completion.TrySetResult(true);
            else
                operation.completed += _ => completion.TrySetResult(true);
            return completion.Task;
        }

        private static TerrainTileReadResult ReadTileAndHash(
            string path,
            long maximumFileBytes)
        {
            var fileInfo = new FileInfo(path);
            if (!fileInfo.Exists)
                throw new FileNotFoundException("Terrain tile file was not found.", path);

            if (fileInfo.Length < HeightTileFileReader.HeaderSize ||
                fileInfo.Length > maximumFileBytes)
            {
                throw new InvalidDataException(
                    "Terrain tile file size is outside the permitted range.");
            }

            return HashTileBytes(File.ReadAllBytes(path), maximumFileBytes, path);
        }

        private static TerrainTileReadResult HashTileBytes(
            byte[] bytes,
            long maximumFileBytes,
            string sourceName)
        {
            if (bytes == null ||
                bytes.Length < HeightTileFileReader.HeaderSize ||
                bytes.Length > maximumFileBytes)
            {
                throw new InvalidDataException(
                    "Terrain tile file size is outside the permitted range: " + sourceName);
            }

            using (SHA256 algorithm = SHA256.Create())
            {
                byte[] digest = algorithm.ComputeHash(bytes);
                string checksum = BitConverter.ToString(digest)
                    .Replace("-", string.Empty)
                    .ToLowerInvariant();

                return new TerrainTileReadResult(bytes, checksum);
            }
        }

        private void ProcessCompletedReads()
        {
            var completedKeys = new List<TileKey>();

            foreach (KeyValuePair<TileKey, Task<TerrainTileReadResult>> pair in readTasks)
            {
                if (!pair.Value.IsCompleted)
                    continue;

                completedKeys.Add(pair.Key);

                if (pair.Value.IsFaulted || pair.Value.IsCanceled)
                {
                    failedTiles[pair.Key] =
                        pair.Value.Exception?.GetBaseException().Message ??
                        "Tile file read was cancelled.";
                    tileLoadStartedAt.Remove(pair.Key);
                    continue;
                }

                if (!desiredTiles.Contains(pair.Key))
                {
                    tileLoadStartedAt.Remove(pair.Key);
                    continue;
                }

                TerrainTileReadResult readResult = pair.Value.Result;
                WorldTerrainManifestTile record = manifestTiles[pair.Key];

                if (readResult.Bytes.LongLength != record.sizeBytes ||
                    record.formatVersion != HeightTileFileReader.CurrentVersion)
                {
                    failedTiles[pair.Key] = "Tile size or format version does not match the terrain manifest.";
                    continue;
                }

                if (!string.Equals(
                        readResult.Sha256,
                        record.checksum,
                        StringComparison.OrdinalIgnoreCase))
                {
                    failedTiles[pair.Key] =
                        "Tile SHA-256 does not match the terrain manifest.";
                    continue;
                }

                if (!HeightTileFileReader.TryDecode(
                        readResult.Bytes,
                        out RuntimeHeightTileData data,
                        out string error))
                {
                    failedTiles[pair.Key] = error;
                    continue;
                }

                if (data.Crc32 != record.crc32)
                {
                    failedTiles[pair.Key] = "Tile CRC32 does not match the terrain manifest.";
                    continue;
                }

                if (data.Width != manifestResolution ||
                    data.Height != manifestResolution)
                {
                    failedTiles[pair.Key] =
                        "Tile dimensions do not match the dataset manifest.";
                    continue;
                }

                const float metadataTolerance = 0.05f;
                if (Mathf.Abs(data.MinimumElevation - record.minimumElevation) > metadataTolerance ||
                    Mathf.Abs(data.MaximumElevation - record.maximumElevation) > metadataTolerance)
                {
                    failedTiles[pair.Key] =
                        "Tile height range does not match the dataset manifest.";
                    continue;
                }

                try
                {
                    HeightTileMeshBuildRequest request =
                        TerrainTileMeshFactory.Schedule(
                            data,
                            pair.Key,
                            worldFrame,
                            verticalScale,
                            jobBatchSize);

                    buildRequests.Add(pair.Key, request);
                }
                catch (Exception exception)
                {
                    failedTiles[pair.Key] = exception.Message;
                }
            }

            foreach (TileKey key in completedKeys)
            {
                if (failedTiles.ContainsKey(key))
                    tileLoadStartedAt.Remove(key);
                readTasks.Remove(key);
            }
        }

        private void ProcessCompletedMeshes()
        {
            var completedKeys = new List<TileKey>();

            foreach (KeyValuePair<TileKey, HeightTileMeshBuildRequest> pair in buildRequests)
            {
                if (!pair.Value.IsCompleted)
                    continue;

                completedKeys.Add(pair.Key);
                Mesh mesh = null;

                try
                {
                    mesh = pair.Value.Complete();

                    if (desiredTiles.Contains(pair.Key))
                    {
                        CreateStagedTile(pair.Key, mesh);
                        mesh = null;
                    }
                }
                catch (Exception exception)
                {
                    failedTiles[pair.Key] = exception.Message;
                    tileLoadStartedAt.Remove(pair.Key);
                }
                finally
                {
                    if (!desiredTiles.Contains(pair.Key))
                        tileLoadStartedAt.Remove(pair.Key);
                    if (mesh != null)
                        Destroy(mesh);

                    pair.Value.Dispose();
                }
            }

            foreach (TileKey key in completedKeys)
                buildRequests.Remove(key);
        }

        private void RecordTileLoadCompleted(TileKey key)
        {
            if (!tileLoadStartedAt.TryGetValue(key, out float startedAt))
                return;

            lastTileLoadMilliseconds =
                Mathf.Max(0f, Time.realtimeSinceStartup - startedAt) * 1000f;
            totalTileLoadMilliseconds += lastTileLoadMilliseconds;
            completedTileLoadCount++;
            tileLoadStartedAt.Remove(key);
        }

        private void CreateStagedTile(TileKey key, Mesh mesh)
        {
            if (stagedTiles.TryGetValue(key, out GameObject previous) && previous != null)
            {
                Destroy(previous);
                stagedTiles.Remove(key);
            }

            var tileObject = new GameObject("Terrain " + key);
            tileObject.SetActive(false);
            tileObject.transform.SetParent(tileRoot, false);
            tileObject.transform.localPosition =
                TerrainTileMeshFactory.GetLocalSouthWest(key, worldFrame);

            TerrainTileView view = tileObject.AddComponent<TerrainTileView>();
            view.SetMesh(mesh, terrainMaterial);
            if (useBathymetricWater && ownedWaterMaterial != null)
            {
                var waterObject = new GameObject("Bathymetric Water " + key);
                waterObject.transform.SetParent(tileObject.transform, false);
                waterObject.AddComponent<MeshFilter>().sharedMesh = mesh;
                MeshRenderer waterRenderer = waterObject.AddComponent<MeshRenderer>();
                waterRenderer.sharedMaterial = ownedWaterMaterial;
                waterRenderer.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
                waterRenderer.receiveShadows = false;
                waterRenderer.lightProbeUsage = UnityEngine.Rendering.LightProbeUsage.Off;
                waterRenderer.reflectionProbeUsage = UnityEngine.Rendering.ReflectionProbeUsage.Off;
                var waterBlock = new MaterialPropertyBlock();
                waterBlock.SetFloat("_VerticalScale", verticalScale);
                Texture2D bathymetry = BathymetricWaterHeightTexture.Create(mesh, verticalScale);
                waterObject.AddComponent<BathymetricWaterHeightTextureOwner>().Set(bathymetry);
                waterBlock.SetTexture("_HeightMap", bathymetry);
                waterRenderer.SetPropertyBlock(waterBlock);
            }
            stagedTiles.Add(key, tileObject);
        }

        private void TryCommitDesiredTileSet()
        {
            if (desiredTiles.Count == 0 || desiredTiles.Count > maxResidentTiles)
                return;

            // Keep the currently visible tile set until every tile in the new
            // coverage is ready. Staged tiles stay inactive, so old and new LOD
            // meshes cannot overlap or create z-fighting during the handover.
            foreach (TileKey key in desiredTiles)
            {
                if (failedTiles.ContainsKey(key))
                    return;

                if (!residentTiles.ContainsKey(key) && !stagedTiles.ContainsKey(key))
                    return;
            }

            var stagedKeys = new List<TileKey>(stagedTiles.Keys);
            foreach (TileKey key in stagedKeys)
            {
                GameObject tileObject = stagedTiles[key];
                stagedTiles.Remove(key);

                if (desiredTiles.Contains(key) && tileObject != null)
                {
                    tileObject.SetActive(true);
                    residentTiles[key] = tileObject;
                    RecordTileLoadCompleted(key);
                    TileActivated?.Invoke(
                        key,
                        tileObject.GetComponent<TerrainTileView>());
                }
                else if (tileObject != null)
                {
                    Destroy(tileObject);
                }
            }

            var removeKeys = new List<TileKey>();
            foreach (TileKey key in residentTiles.Keys)
            {
                if (!desiredTiles.Contains(key))
                    removeKeys.Add(key);
            }

            foreach (TileKey key in removeKeys)
            {
                GameObject tileObject = residentTiles[key];
                TileDeactivated?.Invoke(key);
                if (tileObject != null)
                {
                    tileObject.SetActive(false);
                    Destroy(tileObject);
                }

                residentTiles.Remove(key);
            }

            SmoothResidentTileEdges();
            activeZoom = effectiveZoom;
        }

        private void SmoothResidentTileEdges()
        {
            if (residentTiles.Count == 0 || manifestResolution < 2)
                return;

            var meshes = new Dictionary<TileKey, Mesh>();
            foreach (KeyValuePair<TileKey, GameObject> pair in residentTiles)
            {
                if (pair.Value == null)
                    continue;

                TerrainTileView view = pair.Value.GetComponent<TerrainTileView>();
                if (view != null && view.SharedMesh != null)
                    meshes[pair.Key] = view.SharedMesh;
            }

            SmoothTileMeshEdgesForPreview(meshes, effectiveZoom, manifestResolution);
        }

        /// <summary>
        /// Applies the same shared-edge normal averaging used by streamed runtime
        /// tiles to an already-built tile mesh set. Editor previews call this so
        /// they represent the runtime shading path rather than a mixed FBX/Burst seam.
        /// </summary>
        public static void SmoothTileMeshEdgesForPreview(
            IReadOnlyDictionary<TileKey, Mesh> tileMeshes,
            int zoom,
            int resolution)
        {
            if (tileMeshes == null || tileMeshes.Count == 0 || resolution < 2)
                return;

            int intervals = resolution - 1;
            long worldSampleCount = (1L << Mathf.Clamp(zoom, 0, 30)) * intervals;
            var normalArrays = new Dictionary<TileKey, Vector3[]>();
            var normalSums = new Dictionary<SharedTerrainVertexKey, Vector3>();
            var references = new Dictionary<SharedTerrainVertexKey, List<SharedTerrainVertexReference>>();

            foreach (KeyValuePair<TileKey, Mesh> pair in tileMeshes)
            {
                Mesh mesh = pair.Value;
                if (mesh == null)
                    continue;

                Vector3[] normals = mesh.normals;
                if (normals == null || normals.Length != resolution * resolution)
                    continue;

                normalArrays[pair.Key] = normals;

                for (int row = 0; row < resolution; row++)
                {
                    AddSharedTerrainNormal(
                        pair.Key, row, 0, row * resolution,
                        intervals, worldSampleCount, normals, normalSums, references);
                    AddSharedTerrainNormal(
                        pair.Key, row, intervals, (row * resolution) + intervals,
                        intervals, worldSampleCount, normals, normalSums, references);
                }

                for (int column = 1; column < intervals; column++)
                {
                    AddSharedTerrainNormal(
                        pair.Key, 0, column, column,
                        intervals, worldSampleCount, normals, normalSums, references);
                    AddSharedTerrainNormal(
                        pair.Key, intervals, column,
                        (intervals * resolution) + column,
                        intervals, worldSampleCount, normals, normalSums, references);
                }
            }

            foreach (KeyValuePair<SharedTerrainVertexKey, List<SharedTerrainVertexReference>> pair in references)
            {
                if (!normalSums.TryGetValue(pair.Key, out Vector3 sum))
                    continue;

                Vector3 averaged = sum.sqrMagnitude > 1e-8f ? sum.normalized : Vector3.up;
                foreach (SharedTerrainVertexReference reference in pair.Value)
                {
                    if (normalArrays.TryGetValue(reference.Tile, out Vector3[] normals))
                        normals[reference.VertexIndex] = averaged;
                }
            }

            foreach (KeyValuePair<TileKey, Vector3[]> pair in normalArrays)
            {
                if (tileMeshes.TryGetValue(pair.Key, out Mesh mesh) && mesh != null)
                    mesh.normals = pair.Value;
            }
        }

        private static void AddSharedTerrainNormal(
            TileKey tile,
            int row,
            int column,
            int vertexIndex,
            int intervals,
            long worldSampleCount,
            Vector3[] normals,
            Dictionary<SharedTerrainVertexKey, Vector3> sums,
            Dictionary<SharedTerrainVertexKey, List<SharedTerrainVertexReference>> references)
        {
            long globalX = (((long)tile.X * intervals) + column) % worldSampleCount;
            long globalY = ((long)tile.Y * intervals) + (intervals - row);
            var key = new SharedTerrainVertexKey(globalX, globalY);

            if (sums.TryGetValue(key, out Vector3 sum))
                sums[key] = sum + normals[vertexIndex];
            else
                sums.Add(key, normals[vertexIndex]);

            if (!references.TryGetValue(key, out List<SharedTerrainVertexReference> list))
            {
                list = new List<SharedTerrainVertexReference>(4);
                references.Add(key, list);
            }

            list.Add(new SharedTerrainVertexReference(tile, vertexIndex));
        }

        private string GetSafeTilePath(string relativePath)
        {
            ValidateRelativeTilePath(relativePath);

            string fullPath = Path.GetFullPath(Path.Combine(datasetRoot, relativePath));
            string rootWithSeparator = datasetRoot.TrimEnd(
                Path.DirectorySeparatorChar,
                Path.AltDirectorySeparatorChar) + Path.DirectorySeparatorChar;

            if (!fullPath.StartsWith(rootWithSeparator, StringComparison.Ordinal))
                throw new InvalidDataException("Tile path escapes the dataset directory.");

            return fullPath;
        }

        private static void ValidateRelativeTilePath(string path)
        {
            if (string.IsNullOrWhiteSpace(path) || Path.IsPathRooted(path))
                throw new InvalidDataException("Tile path must be relative.");

            string normalized = path.Replace('\\', '/');
            string[] segments = normalized.Split('/');

            foreach (string segment in segments)
            {
                if (segment == ".." || segment == "." || segment.Length == 0)
                    throw new InvalidDataException("Tile path contains an invalid segment.");
            }

            if (!normalized.EndsWith(".rght", StringComparison.OrdinalIgnoreCase))
                throw new InvalidDataException("Tile path must use the .rght extension.");
        }

        private static void ValidateSha256(string checksum, TileKey key)
        {
            if (string.IsNullOrWhiteSpace(checksum) || checksum.Length != 64)
                throw new InvalidDataException("Tile SHA-256 is invalid for " + key);

            foreach (char value in checksum)
            {
                if (!Uri.IsHexDigit(value))
                    throw new InvalidDataException("Tile SHA-256 is invalid for " + key);
            }
        }

        private static void ValidateManifest(WorldTerrainManifest manifest)
        {
            if (manifest == null ||
                manifest.schemaVersion != 1 ||
                string.IsNullOrWhiteSpace(manifest.datasetId) ||
                manifest.coordinateReferenceSystem != "EPSG:3857" ||
                manifest.tileScheme != "XYZ" ||
                manifest.tileFormat != "RGHT" ||
                manifest.tileFormatVersion != HeightTileFileReader.CurrentVersion ||
                manifest.payloadCompression != "deflate" ||
                manifest.elevationUnit != "metre" ||
                string.IsNullOrWhiteSpace(manifest.verticalDatum) ||
                manifest.tileResolution < 17 ||
                manifest.tileResolution > HeightTileFileReader.MaximumRuntimeResolution ||
                ((manifest.tileResolution - 1) & (manifest.tileResolution - 2)) != 0 ||
                manifest.availableZooms == null ||
                manifest.tiles == null)
            {
                throw new InvalidDataException(
                    "Terrain manifest metadata is not supported by this runtime.");
            }

            if ((manifest.tiles.Length == 0 && manifest.availableZooms.Length != 0) ||
                (manifest.tiles.Length > 0 && manifest.availableZooms.Length == 0))
            {
                throw new InvalidDataException(
                    "Empty terrain manifests must have no zoom levels, and populated manifests must declare zoom levels.");
            }

            var uniqueZooms = new HashSet<int>();
            foreach (int zoom in manifest.availableZooms)
            {
                if (zoom < 0 || zoom > 30 || !uniqueZooms.Add(zoom))
                    throw new InvalidDataException(
                        "Terrain manifest has an invalid or duplicate zoom level.");
            }
        }

        private static bool IsFinite(float value) =>
            !float.IsNaN(value) && !float.IsInfinity(value);

        private void OnDestroy()
        {
            disposed = true;

            foreach (HeightTileMeshBuildRequest request in buildRequests.Values)
            {
                if (request != null)
                    request.Dispose();
            }

            foreach (GameObject tileObject in stagedTiles.Values)
            {
                if (tileObject != null)
                    DestroyOwnedObject(tileObject);
            }

            stagedTiles.Clear();
            buildRequests.Clear();
            readTasks.Clear();
            tileLoadStartedAt.Clear();

            if (ownedTerrainMaterial != null)
                DestroyOwnedObject(ownedTerrainMaterial);

            if (ownedWaterMaterial != null)
                DestroyOwnedObject(ownedWaterMaterial);

            if (waterSurface != null)
                DestroyOwnedObject(waterSurface);
        }

        private static void DestroyOwnedObject(UnityEngine.Object value)
        {
            if (Application.isPlaying)
                Destroy(value);
            else
                DestroyImmediate(value);
        }
    }
}
