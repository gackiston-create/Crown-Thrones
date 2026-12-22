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
    public sealed class LandWaterManifest
    {
        public int schemaVersion;
        public string datasetId;
        public string coordinateReferenceSystem;
        public string tileScheme;
        public string tileFormat;
        public string sampleEncoding;
        public int tileResolution;
        public int[] availableZooms;
        public LandWaterManifestTile[] tiles;
    }

    [Serializable]
    public sealed class LandWaterManifestTile
    {
        public int z;
        public int x;
        public int y;
        public string path;
        public string sha256;
        public int landPixels;
        public int waterPixels;
    }

    /// <summary>
    /// Streams polygon-derived land/water classification alongside active terrain tiles.
    /// Elevation remains independent; this mask defines authoritative coastline topology.
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class LandWaterTileLoader : MonoBehaviour
    {
        [SerializeField] private string dataDirectoryName = "LandWater";
        [SerializeField] private string manifestFileName = "land-water.json";
        [SerializeField] private TerrainTileStreamingController terrainStreamer;
        [SerializeField, Range(1, 128)] private int maxCachedTextures = 24;

        private readonly Dictionary<TileKey, LandWaterManifestTile> records =
            new Dictionary<TileKey, LandWaterManifestTile>();
        private readonly Dictionary<TileKey, TerrainTileView> activeViews =
            new Dictionary<TileKey, TerrainTileView>();
        private readonly Dictionary<TileKey, Texture2D> textureCache =
            new Dictionary<TileKey, Texture2D>();
        private readonly HashSet<TileKey> loading = new HashSet<TileKey>();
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
                foreach (TileKey key in new List<TileKey>(activeViews.Keys))
                    BeginLoad(key);
            }
            catch (Exception exception)
            {
                Debug.LogWarning(
                    "REGNARIS: polygon land/water layer is unavailable. " +
                    exception.Message, this);
            }
        }

        public async Task LoadManifestAsync()
        {
            string persistent = Path.Combine(
                Application.persistentDataPath, dataDirectoryName, manifestFileName);
            byte[] bytes;
            if (File.Exists(persistent))
            {
                bytes = await Task.Run(() => File.ReadAllBytes(persistent));
            }
            else
            {
                string streaming = Path.Combine(
                    Application.streamingAssetsPath, dataDirectoryName, manifestFileName)
                    .Replace('\\', '/');
                bytes = await ReadStreamingBytesAsync(streaming);
            }

            if (disposed)
                return;
            LandWaterManifest manifest = JsonUtility.FromJson<LandWaterManifest>(
                System.Text.Encoding.UTF8.GetString(bytes));
            ValidateManifest(manifest);

            records.Clear();
            manifestResolution = manifest.tileResolution;
            var declaredZooms = new HashSet<int>(manifest.availableZooms);
            var populatedZooms = new HashSet<int>();
            foreach (LandWaterManifestTile record in manifest.tiles)
            {
                var key = new TileKey(record.z, record.x, record.y);
                if (records.ContainsKey(key))
                    throw new InvalidDataException("Duplicate polygon mask tile: " + key);
                if (!declaredZooms.Contains(key.Zoom))
                    throw new InvalidDataException("Undeclared polygon mask zoom: " + key);
                ValidateTileRecord(record, key);
                records.Add(key, record);
                populatedZooms.Add(key.Zoom);
            }
            if (!populatedZooms.SetEquals(declaredZooms))
                throw new InvalidDataException(
                    "Polygon mask zoom levels must match populated tiles.");
            manifestLoaded = true;
        }

        private void HandleTileActivated(TileKey key, TerrainTileView view)
        {
            if (view == null)
                return;
            activeViews[key] = view;
            if (textureCache.TryGetValue(key, out Texture2D cached) && cached != null)
            {
                view.SetLandWaterMask(cached);
                return;
            }
            if (manifestLoaded)
                BeginLoad(key);
        }

        private void HandleTileDeactivated(TileKey key)
        {
            if (activeViews.TryGetValue(key, out TerrainTileView view) && view != null)
                view.SetLandWaterMask(null);
            activeViews.Remove(key);
            TrimCache(maxCachedTextures);
        }

        private async void BeginLoad(TileKey key)
        {
            if (disposed || !manifestLoaded || loading.Contains(key) ||
                !records.TryGetValue(key, out LandWaterManifestTile record))
                return;

            loading.Add(key);
            Texture2D texture = null;
            Texture2D decoded = null;
            try
            {
                byte[] bytes = await ReadTileBytesAsync(record.path);
                if (disposed ||
                    !activeViews.TryGetValue(key, out TerrainTileView activeView) ||
                    activeView == null || !activeView.gameObject.activeInHierarchy)
                    return;

                if (!string.Equals(
                    ComputeSha256(bytes), record.sha256, StringComparison.OrdinalIgnoreCase))
                    throw new InvalidDataException("Polygon mask SHA-256 mismatch: " + key);

                decoded = new Texture2D(2, 2, TextureFormat.RGBA32, false, true);
                if (!decoded.LoadImage(bytes, false) ||
                    decoded.width != manifestResolution || decoded.height != manifestResolution)
                    throw new InvalidDataException("Polygon mask PNG dimensions are invalid: " + key);
                if (SystemInfo.SupportsTextureFormat(TextureFormat.R8))
                {
                    Color32[] pixels = decoded.GetPixels32();
                    byte[] grayscale = new byte[pixels.Length];
                    for (int i = 0; i < pixels.Length; i++) grayscale[i] = pixels[i].r;
                    texture = new Texture2D(manifestResolution, manifestResolution, TextureFormat.R8, false, true)
                    {
                        name = "REGNARIS Polygon Land Water " + key,
                        filterMode = FilterMode.Bilinear,
                        wrapMode = TextureWrapMode.Clamp,
                        anisoLevel = 0
                    };
                    texture.LoadRawTextureData(grayscale);
                    texture.Apply(false, true);
                    DestroyObject(decoded);
                    decoded = null;
                }
                else
                {
                    texture = decoded;
                    decoded = null;
                    texture.name = "REGNARIS Polygon Land Water " + key;
                    texture.filterMode = FilterMode.Bilinear;
                    texture.wrapMode = TextureWrapMode.Clamp;
                    texture.anisoLevel = 0;
                }

                if (activeViews.TryGetValue(key, out TerrainTileView current) &&
                    current == activeView && current != null &&
                    current.gameObject.activeInHierarchy)
                {
                    textureCache[key] = texture;
                    current.SetLandWaterMask(texture);
                    texture = null;
                    TrimCache(maxCachedTextures);
                }
            }
            catch (Exception exception)
            {
                Debug.LogWarning(
                    "REGNARIS: polygon mask tile " + key +
                    " could not be loaded. " + exception.Message, this);
            }
            finally
            {
                if (texture != null)
                    DestroyObject(texture);
                if (decoded != null)
                    DestroyObject(decoded);
                loading.Remove(key);
            }
        }

        private void TrimCache(int targetCount)
        {
            targetCount = Mathf.Max(1, targetCount);
            if (textureCache.Count <= targetCount)
                return;
            var keys = new List<TileKey>(textureCache.Keys);
            foreach (TileKey key in keys)
            {
                if (textureCache.Count <= targetCount)
                    break;
                if (activeViews.ContainsKey(key))
                    continue;
                Texture2D texture = textureCache[key];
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
            string persistent = Path.Combine(
                Application.persistentDataPath, dataDirectoryName,
                relativePath.Replace('/', Path.DirectorySeparatorChar));
            if (File.Exists(persistent))
                return await Task.Run(() => File.ReadAllBytes(persistent));

            string streaming = Path.Combine(
                Application.streamingAssetsPath, dataDirectoryName,
                relativePath.Replace('/', Path.DirectorySeparatorChar))
                .Replace('\\', '/');
            return await ReadStreamingBytesAsync(streaming);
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
                    throw new IOException("Could not read polygon mask: " + request.error);
                return request.downloadHandler.data;
            }
        }

        private static void ValidateManifest(LandWaterManifest manifest)
        {
            if (manifest == null || manifest.schemaVersion != 1 ||
                string.IsNullOrWhiteSpace(manifest.datasetId) ||
                manifest.coordinateReferenceSystem != "EPSG:3857" ||
                manifest.tileScheme != "XYZ" || manifest.tileFormat != "PNG-L" ||
                manifest.sampleEncoding != "UNorm8-0-water-255-land" ||
                manifest.tileResolution < 17 || manifest.tileResolution > 1025 ||
                ((manifest.tileResolution - 1) & (manifest.tileResolution - 2)) != 0 ||
                manifest.availableZooms == null || manifest.tiles == null)
                throw new InvalidDataException("Polygon land/water manifest is unsupported.");

            var zooms = new HashSet<int>();
            foreach (int zoom in manifest.availableZooms)
                if (zoom < 0 || zoom > 30 || !zooms.Add(zoom))
                    throw new InvalidDataException("Polygon mask has invalid zoom levels.");
        }

        private static void ValidateTileRecord(LandWaterManifestTile record, TileKey key)
        {
            string expected = "tiles/" + key.Zoom + "/" + key.X + "/" + key.Y + ".png";
            if (!string.Equals(record.path, expected, StringComparison.Ordinal) ||
                string.IsNullOrWhiteSpace(record.sha256) || record.sha256.Length != 64)
                throw new InvalidDataException("Polygon mask record is invalid: " + key);
            foreach (char character in record.sha256)
                if (!Uri.IsHexDigit(character))
                    throw new InvalidDataException("Polygon mask checksum is invalid: " + key);
        }

        private static void ValidateRelativeTilePath(string path)
        {
            if (string.IsNullOrWhiteSpace(path) || Path.IsPathRooted(path))
                throw new InvalidDataException("Polygon mask path must be relative.");
            foreach (string part in path.Replace('\\', '/').Split('/'))
                if (part.Length == 0 || part == "." || part == "..")
                    throw new InvalidDataException("Polygon mask path contains invalid segments.");
        }

        private static string ComputeSha256(byte[] bytes)
        {
            using (SHA256 algorithm = SHA256.Create())
                return BitConverter.ToString(algorithm.ComputeHash(bytes))
                    .Replace("-", string.Empty).ToLowerInvariant();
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
                if (texture != null)
                    DestroyObject(texture);
            textureCache.Clear();
            activeViews.Clear();
            records.Clear();
            loading.Clear();
        }

        private static void DestroyObject(UnityEngine.Object value)
        {
            if (Application.isPlaying) Destroy(value);
            else DestroyImmediate(value);
        }
    }
}
