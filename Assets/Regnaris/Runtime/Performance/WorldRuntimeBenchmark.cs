using System;
using System.Collections.Generic;
using System.IO;
using System.Text;
using Regnaris.CameraSystem;
using Regnaris.Performance;
using Regnaris.Terrain;
using UnityEngine;
using UnityEngine.Profiling;

namespace Regnaris.Performance
{
    /// <summary>
    /// Repeatable development-build camera and streaming benchmark.
    /// Writes a JSON report and human-readable text summary to persistentDataPath.
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class WorldRuntimeBenchmark : MonoBehaviour
    {
        private enum BenchmarkState
        {
            Idle,
            WarmUp,
            Measuring,
            Completed,
            Failed
        }

        [Serializable]
        private sealed class BenchmarkReport
        {
            public int schemaVersion = 1;
            public string capturedAtUtc;
            public string deviceModel;
            public string deviceName;
            public string operatingSystem;
            public string processor;
            public string graphicsDevice;
            public string graphicsDeviceType;
            public string performanceTier;
            public int processorCount;
            public int systemMemoryMb;
            public int graphicsMemoryMb;
            public float durationSeconds;
            public int frameSamples;
            public float averageFps;
            public float onePercentLowFps;
            public float averageFrameTimeMs;
            public float slowestOnePercentAverageFrameTimeMs;
            public long managedMemoryBeforeBytes;
            public long managedMemoryAfterBytes;
            public long managedMemoryDeltaBytes;
            public long totalAllocatedMemoryBytes;
            public long totalReservedMemoryBytes;
            public long graphicsMemoryCapacityBytes;
            public long activeMeshMemoryBytes;
            public long activeMeshVertices;
            public long activeMeshTriangles;
            public int activeMeshCount;
            public long loadedTextureMemoryBytes;
            public int loadedTextureCount;
            public int completedTileLoadsDuringRun;
            public float averageTileLoadMsDuringRun;
            public float lastTileLoadMs;
            public int residentTilesAtEnd;
            public int peakResidentTiles;
            public int pendingTileReadsAtEnd;
            public int pendingMeshBuildsAtEnd;
            public int failedTileCountAtEnd;
            public string thermalStatusAtStart;
            public string thermalStatusAtEnd;
            public string jsonFilePath;
            public string textFilePath;
        }

        [SerializeField] private HybridProjectionCamera hybridCamera;
        [SerializeField] private TerrainTileStreamingController terrainStreamer;
        [SerializeField] private WorldRuntimeProfile runtimeProfile;
        [SerializeField, Min(0f)] private float warmUpSeconds = 3f;
        [SerializeField, Min(10f)] private float measurementSeconds = 30f;
        [SerializeField, Min(1f)] private float cameraLegSeconds = 15f;

        private readonly List<float> frameTimesMs = new List<float>(4096);
        private BenchmarkState state;
        private float stateStartedAt;
        private float measurementStartedAt;
        private float originalZoom;
        private int lastRequestedTileZoom = -1;
        private int completedTileLoadsAtStart;
        private double tileLoadMillisecondsAtStart;
        private long managedMemoryAtStart;
        private string thermalStatusAtStart = "unavailable";
        private string statusText = "Ready";
        private string lastJsonPath = string.Empty;
        private string lastTextPath = string.Empty;
        private int peakResidentTiles;

        public bool IsRunning =>
            state == BenchmarkState.WarmUp || state == BenchmarkState.Measuring;

        private void Awake()
        {
            ResolveReferences();
        }

        public void Configure(
            HybridProjectionCamera camera,
            TerrainTileStreamingController streamer,
            WorldRuntimeProfile profile)
        {
            hybridCamera = camera;
            terrainStreamer = streamer;
            runtimeProfile = profile;
        }

        private void ResolveReferences()
        {
            if (hybridCamera == null)
                hybridCamera = FindObjectOfType<HybridProjectionCamera>();
            if (terrainStreamer == null)
                terrainStreamer = FindObjectOfType<TerrainTileStreamingController>();
            if (runtimeProfile == null)
                runtimeProfile = FindObjectOfType<WorldRuntimeProfile>();
        }

        private void Update()
        {
            if (!IsRunning)
                return;

            ResolveReferences();
            if (hybridCamera == null || terrainStreamer == null ||
                !terrainStreamer.IsManifestLoaded)
            {
                FinishAsFailed("Terrain manifest or camera became unavailable during benchmark.");
                return;
            }

            float elapsed = Time.realtimeSinceStartup - stateStartedAt;
            if (state == BenchmarkState.WarmUp)
            {
                ApplyCameraRoute(elapsed);
                if (elapsed >= warmUpSeconds)
                    BeginMeasurement();
                return;
            }

            float measurementElapsed = Time.realtimeSinceStartup - measurementStartedAt;
            ApplyCameraRoute(measurementElapsed);
            float frameTime = Time.unscaledDeltaTime * 1000f;
            if (frameTime > 0f && !float.IsNaN(frameTime) && !float.IsInfinity(frameTime))
                frameTimesMs.Add(frameTime);

            peakResidentTiles = Mathf.Max(peakResidentTiles, terrainStreamer.ResidentTileCount);
            if (measurementElapsed >= measurementSeconds)
                FinishBenchmark();
        }

        private void ApplyCameraRoute(float elapsedSeconds)
        {
            float leg = Mathf.Max(1f, cameraLegSeconds);
            float cycle = Mathf.Repeat(elapsedSeconds / leg, 2f);
            float travel = cycle <= 1f ? cycle : 2f - cycle;
            float zoom = Mathf.SmoothStep(0f, 1f, travel);

            hybridCamera.SetZoom(zoom);
            int requestedZoom = hybridCamera.EstimatedTileZoom;
            if (requestedZoom != lastRequestedTileZoom)
            {
                terrainStreamer.RefreshViewFromCamera();
                lastRequestedTileZoom = requestedZoom;
            }
        }

        private void BeginMeasurement()
        {
            frameTimesMs.Clear();
            completedTileLoadsAtStart = terrainStreamer.CompletedTileLoadCount;
            tileLoadMillisecondsAtStart = terrainStreamer.TotalTileLoadMilliseconds;
            managedMemoryAtStart = Profiler.GetMonoUsedSizeLong();
            thermalStatusAtStart = ReadThermalStatus();
            peakResidentTiles = terrainStreamer.ResidentTileCount;
            lastRequestedTileZoom = -1;
            measurementStartedAt = Time.realtimeSinceStartup;
            state = BenchmarkState.Measuring;
            statusText = "Measuring camera and tile streaming...";
        }

        public void StartBenchmark()
        {
            ResolveReferences();
            if (IsRunning)
                return;

            if (hybridCamera == null || terrainStreamer == null)
            {
                statusText = "Benchmark unavailable: camera or terrain streamer was not found.";
                state = BenchmarkState.Failed;
                return;
            }

            if (!terrainStreamer.IsManifestLoaded)
            {
                statusText = "Benchmark unavailable: global terrain manifest is not loaded.";
                state = BenchmarkState.Failed;
                return;
            }

            originalZoom = hybridCamera.Zoom01;
            frameTimesMs.Clear();
            lastRequestedTileZoom = -1;
            stateStartedAt = Time.realtimeSinceStartup;
            state = BenchmarkState.WarmUp;
            statusText = "Warming up...";
        }

        private void FinishAsFailed(string reason)
        {
            if (hybridCamera != null)
                hybridCamera.SetZoom(originalZoom);
            state = BenchmarkState.Failed;
            statusText = reason;
        }

        private void FinishBenchmark()
        {
            if (hybridCamera != null)
                hybridCamera.SetZoom(originalZoom);

            try
            {
                BenchmarkReport report = CreateReport();
                string stamp = DateTime.UtcNow.ToString("yyyyMMdd-HHmmss");
                string root = Path.Combine(Application.persistentDataPath, "REGNARIS-Benchmark");
                Directory.CreateDirectory(root);

                lastJsonPath = Path.Combine(root, "benchmark-" + stamp + ".json");
                lastTextPath = Path.Combine(root, "benchmark-" + stamp + ".txt");
                report.jsonFilePath = lastJsonPath;
                report.textFilePath = lastTextPath;

                File.WriteAllText(lastJsonPath, JsonUtility.ToJson(report, true), Encoding.UTF8);
                File.WriteAllText(lastTextPath, BuildTextSummary(report), Encoding.UTF8);

                state = BenchmarkState.Completed;
                statusText = "Benchmark complete. Reports saved to persistent storage.";
            }
            catch (Exception exception)
            {
                state = BenchmarkState.Failed;
                statusText = "Could not save benchmark report: " + exception.GetType().Name;
            }
        }

        private BenchmarkReport CreateReport()
        {
            float[] sorted = frameTimesMs.ToArray();
            Array.Sort(sorted);
            float averageFrameMs = 0f;
            for (int i = 0; i < sorted.Length; i++)
                averageFrameMs += sorted[i];
            if (sorted.Length > 0)
                averageFrameMs /= sorted.Length;

            int slowCount = sorted.Length > 0
                ? Mathf.Max(1, Mathf.CeilToInt(sorted.Length * 0.01f))
                : 0;
            float slowestOnePercentAverage = 0f;
            for (int i = Mathf.Max(0, sorted.Length - slowCount); i < sorted.Length; i++)
                slowestOnePercentAverage += sorted[i];
            if (slowCount > 0)
                slowestOnePercentAverage /= slowCount;

            int tileLoads = terrainStreamer.CompletedTileLoadCount - completedTileLoadsAtStart;
            double tileLoadMilliseconds =
                terrainStreamer.TotalTileLoadMilliseconds - tileLoadMillisecondsAtStart;

            long meshMemory;
            long vertices;
            long triangles;
            int meshCount;
            MeasureActiveMeshes(out meshMemory, out vertices, out triangles, out meshCount);

            long textureMemory;
            int textureCount;
            MeasureLoadedTextures(out textureMemory, out textureCount);

            long managedAfter = Profiler.GetMonoUsedSizeLong();
            float measuredSeconds = Mathf.Max(0.001f, Time.realtimeSinceStartup - measurementStartedAt);

            return new BenchmarkReport
            {
                capturedAtUtc = DateTime.UtcNow.ToString("yyyy-MM-ddTHH:mm:ss.fffZ"),
                deviceModel = SystemInfo.deviceModel,
                deviceName = SystemInfo.deviceName,
                operatingSystem = SystemInfo.operatingSystem,
                processor = SystemInfo.processorType,
                graphicsDevice = SystemInfo.graphicsDeviceName,
                graphicsDeviceType = SystemInfo.graphicsDeviceType.ToString(),
                performanceTier = runtimeProfile != null
                    ? runtimeProfile.ActiveTier.ToString()
                    : "unknown",
                processorCount = SystemInfo.processorCount,
                systemMemoryMb = SystemInfo.systemMemorySize,
                graphicsMemoryMb = SystemInfo.graphicsMemorySize,
                durationSeconds = measuredSeconds,
                frameSamples = sorted.Length,
                averageFps = averageFrameMs > 0f ? 1000f / averageFrameMs : 0f,
                onePercentLowFps = slowestOnePercentAverage > 0f
                    ? 1000f / slowestOnePercentAverage
                    : 0f,
                averageFrameTimeMs = averageFrameMs,
                slowestOnePercentAverageFrameTimeMs = slowestOnePercentAverage,
                managedMemoryBeforeBytes = managedMemoryAtStart,
                managedMemoryAfterBytes = managedAfter,
                managedMemoryDeltaBytes = managedAfter - managedMemoryAtStart,
                totalAllocatedMemoryBytes = Profiler.GetTotalAllocatedMemoryLong(),
                totalReservedMemoryBytes = Profiler.GetTotalReservedMemoryLong(),
                graphicsMemoryCapacityBytes = (long)SystemInfo.graphicsMemorySize * 1024L * 1024L,
                activeMeshMemoryBytes = meshMemory,
                activeMeshVertices = vertices,
                activeMeshTriangles = triangles,
                activeMeshCount = meshCount,
                loadedTextureMemoryBytes = textureMemory,
                loadedTextureCount = textureCount,
                completedTileLoadsDuringRun = Mathf.Max(0, tileLoads),
                averageTileLoadMsDuringRun = tileLoads > 0
                    ? (float)(tileLoadMilliseconds / tileLoads)
                    : 0f,
                lastTileLoadMs = terrainStreamer.LastTileLoadMilliseconds,
                residentTilesAtEnd = terrainStreamer.ResidentTileCount,
                peakResidentTiles = peakResidentTiles,
                pendingTileReadsAtEnd = terrainStreamer.PendingReadCount,
                pendingMeshBuildsAtEnd = terrainStreamer.PendingMeshCount,
                failedTileCountAtEnd = terrainStreamer.FailedTileCount,
                thermalStatusAtStart = thermalStatusAtStart,
                thermalStatusAtEnd = ReadThermalStatus()
            };
        }

        private static void MeasureActiveMeshes(
            out long memoryBytes,
            out long vertexCount,
            out long triangleCount,
            out int meshCount)
        {
            memoryBytes = 0;
            vertexCount = 0;
            triangleCount = 0;
            meshCount = 0;
            var seen = new HashSet<int>();
            MeshFilter[] filters = FindObjectsOfType<MeshFilter>();
            foreach (MeshFilter filter in filters)
            {
                if (filter == null || filter.sharedMesh == null)
                    continue;

                Mesh mesh = filter.sharedMesh;
                if (!seen.Add(mesh.GetInstanceID()))
                    continue;

                meshCount++;
                memoryBytes += Profiler.GetRuntimeMemorySizeLong(mesh);
                vertexCount += mesh.vertexCount;
                for (int subMesh = 0; subMesh < mesh.subMeshCount; subMesh++)
                    triangleCount += mesh.GetIndexCount(subMesh) / 3L;
            }
        }

        private static void MeasureLoadedTextures(out long memoryBytes, out int textureCount)
        {
            memoryBytes = 0;
            textureCount = 0;
            var seen = new HashSet<int>();
            Texture2D[] textures = Resources.FindObjectsOfTypeAll<Texture2D>();
            foreach (Texture2D texture in textures)
            {
                if (texture == null || !seen.Add(texture.GetInstanceID()))
                    continue;

                textureCount++;
                memoryBytes += Profiler.GetRuntimeMemorySizeLong(texture);
            }
        }

        private static string ReadThermalStatus()
        {
#if UNITY_ANDROID && !UNITY_EDITOR
            try
            {
                using (AndroidJavaClass unityPlayer =
                       new AndroidJavaClass("com.unity3d.player.UnityPlayer"))
                using (AndroidJavaObject activity =
                       unityPlayer.GetStatic<AndroidJavaObject>("currentActivity"))
                using (AndroidJavaObject powerManager =
                       activity.Call<AndroidJavaObject>("getSystemService", "power"))
                {
                    if (powerManager == null)
                        return "unavailable";
                    int status = powerManager.Call<int>("getCurrentThermalStatus");
                    switch (status)
                    {
                        case 0: return "none";
                        case 1: return "light";
                        case 2: return "moderate";
                        case 3: return "severe";
                        case 4: return "critical";
                        case 5: return "emergency";
                        case 6: return "shutdown";
                        default: return "unknown-" + status;
                    }
                }
            }
            catch (Exception exception)
            {
                return "unavailable-" + exception.GetType().Name;
            }
#else
            return "unsupported-on-this-platform";
#endif
        }

        private static string BuildTextSummary(BenchmarkReport report)
        {
            var text = new StringBuilder(1024);
            text.AppendLine("REGNARIS ANDROID BENCHMARK");
            text.AppendLine("Captured UTC: " + report.capturedAtUtc);
            text.AppendLine("Device: " + report.deviceModel + " (" + report.deviceName + ")");
            text.AppendLine("OS: " + report.operatingSystem);
            text.AppendLine("CPU: " + report.processor + " / " + report.processorCount + " cores");
            text.AppendLine("GPU: " + report.graphicsDevice + " / " + report.graphicsDeviceType);
            text.AppendLine("RAM: " + report.systemMemoryMb + " MB; graphics memory capacity: " + report.graphicsMemoryMb + " MB");
            text.AppendLine("Profile: " + report.performanceTier);
            text.AppendLine("Duration: " + report.durationSeconds.ToString("F2") + " s");
            text.AppendLine("Average FPS: " + report.averageFps.ToString("F2"));
            text.AppendLine("1% low FPS: " + report.onePercentLowFps.ToString("F2"));
            text.AppendLine("Average frame time: " + report.averageFrameTimeMs.ToString("F2") + " ms");
            text.AppendLine("Slowest 1% average frame time: " + report.slowestOnePercentAverageFrameTimeMs.ToString("F2") + " ms");
            text.AppendLine("Active meshes: " + report.activeMeshCount + "; vertices: " + report.activeMeshVertices + "; triangles: " + report.activeMeshTriangles);
            text.AppendLine("Active mesh memory: " + report.activeMeshMemoryBytes + " bytes");
            text.AppendLine("Loaded textures: " + report.loadedTextureCount + "; memory: " + report.loadedTextureMemoryBytes + " bytes");
            text.AppendLine("Managed memory delta: " + report.managedMemoryDeltaBytes + " bytes");
            text.AppendLine("Unity allocated/reserved memory: " + report.totalAllocatedMemoryBytes + " / " + report.totalReservedMemoryBytes + " bytes");
            text.AppendLine("Tile loads during run: " + report.completedTileLoadsDuringRun);
            text.AppendLine("Average tile load: " + report.averageTileLoadMsDuringRun.ToString("F2") + " ms");
            text.AppendLine("Last tile load: " + report.lastTileLoadMs.ToString("F2") + " ms");
            text.AppendLine("Resident tiles end/peak: " + report.residentTilesAtEnd + " / " + report.peakResidentTiles);
            text.AppendLine("Pending reads/mesh builds: " + report.pendingTileReadsAtEnd + " / " + report.pendingMeshBuildsAtEnd);
            text.AppendLine("Failed tiles at end: " + report.failedTileCountAtEnd);
            text.AppendLine("Thermal status: " + report.thermalStatusAtStart + " -> " + report.thermalStatusAtEnd);
            text.AppendLine("JSON: " + report.jsonFilePath);
            return text.ToString();
        }

#if UNITY_EDITOR || DEVELOPMENT_BUILD
        private void OnGUI()
        {
            float width = Mathf.Min(340f, Screen.width - 24f);
            const float left = 12f;
            const float top = 12f;
            GUI.Box(new Rect(left, top, width, 126f), "REGNARIS Benchmark");

            if (!IsRunning)
            {
                string buttonLabel = state == BenchmarkState.Completed
                    ? "Run benchmark again"
                    : "Run camera + streaming benchmark";
                if (GUI.Button(new Rect(left + 12f, top + 28f, width - 24f, 34f), buttonLabel))
                    StartBenchmark();
            }

            GUI.Label(
                new Rect(left + 12f, top + 68f, width - 24f, 48f),
                statusText + (string.IsNullOrEmpty(lastJsonPath) ? string.Empty : "\n" + lastJsonPath));
        }
#endif
    }
}
