using System;
using System.Collections.Generic;
using System.IO;
using System.Security.Cryptography;
using System.Threading.Tasks;
using Regnaris.Streaming;
using UnityEngine;
using UnityEngine.Networking;

namespace Regnaris.Terrain
{
    [Serializable]
    public sealed class NaturalLandCoverManifest
    {
        public int schemaVersion;
        public string datasetId;
        public string coordinateReferenceSystem;
        public string tileScheme;
        public string tileFormat;
        public int tileResolution;
        public int[] availableZooms;
        public NaturalLandCoverManifestTile[] tiles;
    }

    [Serializable]
    public sealed class NaturalLandCoverManifestTile
    {
        public int z;
        public int x;
        public int y;
        public string path;
        public string checksum;
        public int width;
        public int height;
    }

    /// <summary>
    /// Loads optional natural land-cover PNG tiles for the active terrain XYZ tiles.
    /// The layer is independent of terrain and remains transparent when source
    /// classes are excluded or when a naturalness mask is not available.
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class NaturalLandCoverTileLoader : MonoBehaviour
    {
        [SerializeField] private string dataDirectoryName = "NaturalLandCover";
        [SerializeField] private string manifestFileName = "natural-landcover.json";
        [SerializeField] private TerrainTileStreamingController terrainStreamer;
        [SerializeField, Range(1, 128)] private int maxCachedTextures = 48;

        private readonly Dictionary<TileKey, NaturalLandCoverManifestTile> records =
            new Dictionary<TileKey, NaturalLandCoverManifestTile>();
        private readonly Dictionary<TileKey, TerrainTileView> activeViews =
            new Dictionary<TileKey, TerrainTileView>();
        private readonly HashSet<TileKey> loading = new HashSet<TileKey>();
        private readonly Dictionary<TileKey, Texture2D> textureCache =
            new Dictionary<TileKey, Texture2D>();
        private readonly LinkedList<TileKey> cacheLru = new LinkedList<TileKey>();
        private readonly Dictionary<TileKey, LinkedListNode<TileKey>> cacheNodes =
            new Dictionary<TileKey, LinkedListNode<TileKey>>();
        private bool subscribed;
        private bool manifestLoaded;
        private int manifestResolution;
        private bool disposed;

        public bool IsManifestLoaded => manifestLoaded;
        public int AvailableTileCount => records.Count;

        private void Awake()
        {
            if (terrainStreamer == null)
                terrainStreamer = GetComponent<TerrainTileStreamingController>();
            Subscribe();
        }

        public void Configure(TerrainTileStreamingController streamer)
        {
            terrainStreamer = streamer;
            Subscribe();
        }

        private void Subscribe()
        {
            if (subscribed || terrainStreamer == null)
                return;

            terrainStreamer.TileActivated += HandleTileActivated;
            terrainStreamer.TileDeactivated += HandleTileDeactivated;
            Application.lowMemory += HandleLowMemory;
            subscribed = true;
        }

        private async void Start()
        {
            try
            {
                await LoadManifestAsync();
                if (disposed || !manifestLoaded)
                    return;

                var activeKeys = new List<TileKey>(activeViews.Keys);
                foreach (TileKey key in activeKeys)
                    BeginLoad(key);
            }
            catch (Exception exception)
            {
                Debug.LogWarning(
                    "REGNARIS: natural land-cover layer is unavailable. " +
                    exception.Message,
                    this);
            }
        }

        public async Task LoadManifestAsync()
        {
            string persistentRoot = Path.Combine(
                Application.persistentDataPath,
                dataDirectoryName);
            string persistentManifest = Path.Combine(
                persistentRoot,
                manifestFileName);

            byte[] bytes;
            if (File.Exists(persistentManifest))
            {
                bytes = await Task.Run(() => File.ReadAllBytes(persistentManifest));
            }
            else
            {
                string streamingManifest = Path.Combine(
                    Application.streamingAssetsPath,
                    dataDirectoryName,
                    manifestFileName).Replace('\\', '/');
                bytes = await ReadStreamingBytesAsync(streamingManifest);
            }

            if (disposed)
                return;

            string json = System.Text.Encoding.UTF8.GetString(bytes);
            NaturalLandCoverManifest manifest =
                JsonUtility.FromJson<NaturalLandCoverManifest>(json);
            ValidateManifest(manifest);

            records.Clear();
            manifestResolution = manifest.tileResolution;
            var declaredZooms = new HashSet<int>(manifest.availableZooms);
            var populatedZooms = new HashSet<int>();
            foreach (NaturalLandCoverManifestTile record in manifest.tiles)
            {
                var key = new TileKey(record.z, record.x, record.y);
                if (records.ContainsKey(key))
                    throw new InvalidDataException(
                        "Duplicate natural land-cover tile: " + key);

                if (!declaredZooms.Contains(key.Zoom))
                    throw new InvalidDataException(
                        "Natural land-cover tile zoom is not declared: " + key);

                ValidateTileRecord(record, key, manifestResolution);
                records.Add(key, record);
                populatedZooms.Add(key.Zoom);
            }

            if (!populatedZooms.SetEquals(declaredZooms))
                throw new InvalidDataException(
                    "Natural land-cover zoom levels must match the populated tiles.");

            manifestLoaded = true;
        }

        private void HandleTileActivated(TileKey key, TerrainTileView view)
        {
            if (view == null)
                return;

            activeViews[key] = view;
            if (textureCache.TryGetValue(key, out Texture2D cached) && cached != null)
            {
                TouchCacheEntry(key);
                view.SetNaturalMask(cached);
                return;
            }

            if (manifestLoaded)
                BeginLoad(key);
        }

        private void HandleTileDeactivated(TileKey key)
        {
            if (activeViews.TryGetValue(key, out TerrainTileView view) && view != null)
                view.SetNaturalMask(null);

            activeViews.Remove(key);
            TrimCache(maxCachedTextures);
        }

        private async void BeginLoad(TileKey key)
        {
            if (disposed || !manifestLoaded || loading.Contains(key) ||
                !records.TryGetValue(key, out NaturalLandCoverManifestTile record))
                return;

            loading.Add(key);
            Texture2D texture = null;

            try
            {
                byte[] bytes = await ReadTileBytesAsync(record.path);
                if (disposed ||
                    !activeViews.TryGetValue(key, out TerrainTileView activeView) ||
                    activeView == null ||
                    !activeView.gameObject.activeInHierarchy)
                {
                    return;
                }

                string checksum = ComputeSha256(bytes);
                if (!string.Equals(
                        checksum,
                        record.checksum,
                        StringComparison.OrdinalIgnoreCase))
                {
                    throw new InvalidDataException(
                        "Natural land-cover SHA-256 mismatch for tile " + key);
                }

                texture = new Texture2D(
                    2,
                    2,
                    TextureFormat.RGBA32,
                    false,
                    false)
                {
                    name = "REGNARIS Natural Mask " + key,
                    filterMode = FilterMode.Point,
                    wrapMode = TextureWrapMode.Clamp,
                    anisoLevel = 0
                };

                if (!texture.LoadImage(bytes, false) ||
                    texture.width != record.width ||
                    texture.height != record.height)
                {
                    throw new InvalidDataException(
                        "Natural land-cover PNG dimensions are invalid for tile " + key);
                }

                if (activeViews.TryGetValue(key, out TerrainTileView view) &&
                    view == activeView &&
                    view != null &&
                    view.gameObject.activeInHierarchy)
                {
                    AddCacheEntry(key, texture);
                    view.SetNaturalMask(texture);
                    texture = null;
                }
            }
            catch (Exception exception)
            {
                Debug.LogWarning(
                    "REGNARIS: natural land-cover tile " + key +
                    " could not be loaded. " + exception.Message,
                    this);
            }
            finally
            {
                if (texture != null)
                    DestroyObject(texture);
                loading.Remove(key);
            }
        }

        private void AddCacheEntry(TileKey key, Texture2D texture)
        {
            if (textureCache.TryGetValue(key, out Texture2D previous) &&
                previous != null && previous != texture)
            {
                DestroyObject(previous);
            }

            textureCache[key] = texture;
            TouchCacheEntry(key);
            TrimCache(maxCachedTextures);
        }

        private void TouchCacheEntry(TileKey key)
        {
            if (cacheNodes.TryGetValue(key, out LinkedListNode<TileKey> node))
                cacheLru.Remove(node);

            cacheNodes[key] = cacheLru.AddFirst(key);
        }

        private void TrimCache(int targetCount)
        {
            targetCount = Mathf.Max(1, targetCount);
            LinkedListNode<TileKey> node = cacheLru.Last;
            while (textureCache.Count > targetCount && node != null)
            {
                LinkedListNode<TileKey> previous = node.Previous;
                TileKey key = node.Value;
                if (!activeViews.ContainsKey(key))
                    RemoveCacheEntry(key);
                node = previous;
            }
        }

        private void RemoveCacheEntry(TileKey key)
        {
            if (cacheNodes.TryGetValue(key, out LinkedListNode<TileKey> node))
            {
                cacheLru.Remove(node);
                cacheNodes.Remove(key);
            }

            if (textureCache.TryGetValue(key, out Texture2D texture))
            {
                textureCache.Remove(key);
                if (texture != null)
                    DestroyObject(texture);
            }
        }

        private void HandleLowMemory()
        {
            TrimCache(8);
        }

        private async Task<byte[]> ReadTileBytesAsync(string relativePath)
        {
            ValidateRelativeTilePath(relativePath);

            string persistentPath = Path.Combine(
                Application.persistentDataPath,
                dataDirectoryName,
                relativePath.Replace('/', Path.DirectorySeparatorChar));
            if (File.Exists(persistentPath))
                return await Task.Run(() => File.ReadAllBytes(persistentPath));

            string streamingPath = Path.Combine(
                Application.streamingAssetsPath,
                dataDirectoryName,
                relativePath.Replace('/', Path.DirectorySeparatorChar))
                .Replace('\\', '/');
            return await ReadStreamingBytesAsync(streamingPath);
        }

        private static async Task<byte[]> ReadStreamingBytesAsync(string path)
        {
            using (UnityWebRequest request = UnityWebRequest.Get(path))
            {
                var completion = new TaskCompletionSource<bool>();
                UnityWebRequestAsyncOperation operation = request.SendWebRequest();
                if (operation.isDone)
                    completion.TrySetResult(true);
                else
                    operation.completed += _ => completion.TrySetResult(true);
                await completion.Task;

                if (request.result != UnityWebRequest.Result.Success)
                    throw new IOException(
                        "Could not read natural land-cover asset: " + request.error);

                return request.downloadHandler.data;
            }
        }

        private static void ValidateManifest(NaturalLandCoverManifest manifest)
        {
            if (manifest == null ||
                manifest.schemaVersion != 1 ||
                string.IsNullOrWhiteSpace(manifest.datasetId) ||
                manifest.coordinateReferenceSystem != "EPSG:3857" ||
                manifest.tileScheme != "XYZ" ||
                manifest.tileFormat != "PNG RGBA" ||
                manifest.tileResolution < 17 ||
                manifest.tileResolution > 513 ||
                ((manifest.tileResolution - 1) & (manifest.tileResolution - 2)) != 0 ||
                manifest.availableZooms == null ||
                manifest.tiles == null)
            {
                throw new InvalidDataException(
                    "Natural land-cover manifest metadata is not supported.");
            }

            var zooms = new HashSet<int>();
            foreach (int zoom in manifest.availableZooms)
            {
                if (zoom < 0 || zoom > 30 || !zooms.Add(zoom))
                    throw new InvalidDataException(
                        "Natural land-cover manifest has an invalid zoom level.");
            }
        }

        private static void ValidateTileRecord(
            NaturalLandCoverManifestTile record,
            TileKey key,
            int expectedResolution)
        {
            if (record.width != expectedResolution ||
                record.height != expectedResolution ||
                record.width > 513 || record.height > 513)
                throw new InvalidDataException(
                    "Natural land-cover tile dimensions are invalid: " + key);

            string expected = "tiles/" + key.Zoom + "/" + key.X + "/" + key.Y + ".png";
            if (!string.Equals(record.path, expected, StringComparison.Ordinal))
                throw new InvalidDataException(
                    "Natural land-cover path does not match XYZ identity: " + key);

            if (string.IsNullOrWhiteSpace(record.checksum) ||
                record.checksum.Length != 64)
                throw new InvalidDataException(
                    "Natural land-cover checksum is invalid: " + key);

            foreach (char character in record.checksum)
            {
                if (!Uri.IsHexDigit(character))
                    throw new InvalidDataException(
                        "Natural land-cover checksum is invalid: " + key);
            }
        }

        private static void ValidateRelativeTilePath(string path)
        {
            if (string.IsNullOrWhiteSpace(path) || Path.IsPathRooted(path))
                throw new InvalidDataException("Natural land-cover path must be relative.");

            string[] segments = path.Replace('\\', '/').Split('/');
            foreach (string segment in segments)
            {
                if (segment.Length == 0 || segment == "." || segment == "..")
                    throw new InvalidDataException(
                        "Natural land-cover path contains an invalid segment.");
            }
        }

        private static string ComputeSha256(byte[] bytes)
        {
            using (SHA256 algorithm = SHA256.Create())
            {
                byte[] digest = algorithm.ComputeHash(bytes);
                return BitConverter.ToString(digest)
                    .Replace("-", string.Empty)
                    .ToLowerInvariant();
            }
        }

        private void OnDestroy()
        {
            disposed = true;
            if (subscribed && terrainStreamer != null)
            {
                terrainStreamer.TileActivated -= HandleTileActivated;
                terrainStreamer.TileDeactivated -= HandleTileDeactivated;
            }
            Application.lowMemory -= HandleLowMemory;

            foreach (Texture2D texture in textureCache.Values)
            {
                if (texture != null)
                    DestroyObject(texture);
            }
            textureCache.Clear();
            cacheLru.Clear();
            cacheNodes.Clear();
            activeViews.Clear();
            records.Clear();
            loading.Clear();
        }

        private static void DestroyObject(UnityEngine.Object value)
        {
            if (Application.isPlaying)
                Destroy(value);
            else
                DestroyImmediate(value);
        }
    }
}
