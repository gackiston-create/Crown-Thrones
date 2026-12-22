using Regnaris.Terrain;
using UnityEngine;
using UnityEngine.Rendering;

namespace Regnaris.Performance
{
    public enum RuntimePerformanceTier
    {
        Low,
        Balanced,
        High
    }

    /// <summary>
    /// Selects conservative runtime limits from reported device capabilities.
    /// This does not assume a device model. It can be overridden in the Inspector.
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class WorldRuntimeProfile : MonoBehaviour
    {
        [SerializeField] private TerrainTileStreamingController terrainStreamer;
        [SerializeField] private bool detectTierAutomatically = true;
        [SerializeField] private RuntimePerformanceTier overrideTier =
            RuntimePerformanceTier.Balanced;
        [SerializeField] private int targetFrameRate = 60;

        public RuntimePerformanceTier ActiveTier { get; private set; }
        public bool SupportsComputeShaders { get; private set; }
        public bool UsesVulkan { get; private set; }

        private void Awake()
        {
            if (terrainStreamer == null)
                terrainStreamer = GetComponent<TerrainTileStreamingController>();

            SupportsComputeShaders = SystemInfo.supportsComputeShaders;
            UsesVulkan = SystemInfo.graphicsDeviceType == GraphicsDeviceType.Vulkan;

            ActiveTier = detectTierAutomatically
                ? DetectTier()
                : overrideTier;

            ApplyTier(ActiveTier);
            Application.lowMemory += HandleLowMemory;
        }

        private void OnDestroy()
        {
            Application.lowMemory -= HandleLowMemory;
        }

        public void ApplyTier(RuntimePerformanceTier tier)
        {
            ActiveTier = tier;
            Application.targetFrameRate = Mathf.Clamp(targetFrameRate, 30, 120);
            QualitySettings.vSyncCount = 0;
            QualitySettings.maximumLODLevel = 0;

            if (tier == RuntimePerformanceTier.Low)
            {
                Application.targetFrameRate = 30;
                QualitySettings.lodBias = 0.8f;
                QualitySettings.shadowDistance = 35f;
                QualitySettings.antiAliasing = 0;
                terrainStreamer?.ConfigureRuntimeBudget(1, 1, 1, 9);
            }
            else if (tier == RuntimePerformanceTier.Balanced)
            {
                Application.targetFrameRate = 45;
                QualitySettings.lodBias = 1.0f;
                QualitySettings.shadowDistance = 60f;
                QualitySettings.antiAliasing = 2;
                terrainStreamer?.ConfigureRuntimeBudget(1, 2, 2, 10);
            }
            else
            {
                QualitySettings.lodBias = 1.25f;
                QualitySettings.shadowDistance = 90f;
                QualitySettings.antiAliasing = 2;
                terrainStreamer?.ConfigureRuntimeBudget(1, 3, 3, 11);
            }

            // Do not request compute-only paths on hardware that reports no support.
            // Vulkan is recorded separately because it is a device capability check,
            // not a promise that every optional effect will be performant.
        }

        private RuntimePerformanceTier DetectTier()
        {
            int systemMemory = SystemInfo.systemMemorySize;
            int graphicsMemory = SystemInfo.graphicsMemorySize;
            int processors = SystemInfo.processorCount;

            if (systemMemory < 5000 ||
                (graphicsMemory > 0 && graphicsMemory < 512) ||
                processors <= 4)
            {
                return RuntimePerformanceTier.Low;
            }

            if (systemMemory < 8000 ||
                (graphicsMemory > 0 && graphicsMemory < 2048) ||
                processors <= 6)
            {
                return RuntimePerformanceTier.Balanced;
            }

            return RuntimePerformanceTier.High;
        }

        private void HandleLowMemory()
        {
            // Release old streamed tiles before the device terminates the process.
            if (terrainStreamer != null)
                terrainStreamer.ConfigureRuntimeBudget(1, 1, 1, 9);

            QualitySettings.lodBias = 0.6f;
            QualitySettings.shadowDistance = 20f;
            Resources.UnloadUnusedAssets();
        }
    }
}
