using Regnaris.CameraSystem;
using Regnaris.Terrain;
using Regnaris.Performance;
using UnityEngine;

namespace Regnaris.Bootstrap
{
    /// <summary>
    /// Temporary procedural terrain for first-run smoke testing.
    /// Production terrain must come from validated geospatial tile assets.
    /// </summary>
    public sealed class RegnarisWorldBootstrap : MonoBehaviour
    {
        [SerializeField] private Material terrainMaterialAsset;
        [SerializeField] private bool buildProceduralPreviewOnStart = false;
        [SerializeField, Range(17, 257)] private int previewResolution = 129;
        [SerializeField, Min(100f)] private float previewTileSize = 40075016.6856f;
        [SerializeField, Min(1f)] private float previewVerticalScale = 1150f;
        [SerializeField, Range(0.5f, 8f)] private float terrainVerticalExaggeration = 4f;

        private Material runtimeTerrainMaterial;
        private HybridProjectionCamera hybridCamera;

        private void Awake()
        {
            runtimeTerrainMaterial = terrainMaterialAsset != null
                ? new Material(terrainMaterialAsset)
                {
                    name = "REGNARIS Runtime Terrain Material"
                }
                : CreatePreviewMaterial();

            Camera camera = EnsureCamera();
            hybridCamera = camera.GetComponent<HybridProjectionCamera>();

            TerrainTileStreamingController streaming =
                GetComponent<TerrainTileStreamingController>();

            if (streaming == null)
                streaming = gameObject.AddComponent<TerrainTileStreamingController>();

            streaming.Configure(
                hybridCamera,
                runtimeTerrainMaterial,
                0,
                0f,
                0f);
            streaming.VerticalScale = terrainVerticalExaggeration;
            hybridCamera.CameraPitch = 55f;

            NaturalLandCoverTileLoader naturalLandCover =
                GetComponent<NaturalLandCoverTileLoader>();
            if (naturalLandCover == null)
                naturalLandCover = gameObject.AddComponent<NaturalLandCoverTileLoader>();
            naturalLandCover.Configure(streaming);

            LandWaterTileLoader landWater = GetComponent<LandWaterTileLoader>();
            if (landWater == null)
                landWater = gameObject.AddComponent<LandWaterTileLoader>();
            landWater.Configure(streaming);

            HybridMapInputController input =
                GetComponent<HybridMapInputController>();

            if (input == null)
                input = gameObject.AddComponent<HybridMapInputController>();

            input.Configure(hybridCamera, streaming);

            WorldRuntimeProfile profile = GetComponent<WorldRuntimeProfile>();
            if (profile == null)
                profile = gameObject.AddComponent<WorldRuntimeProfile>();

#if UNITY_EDITOR || DEVELOPMENT_BUILD
            if (Debug.isDebugBuild)
            {
                WorldRuntimeBenchmark benchmark = GetComponent<WorldRuntimeBenchmark>();
                if (benchmark == null)
                    benchmark = gameObject.AddComponent<WorldRuntimeBenchmark>();
                benchmark.Configure(hybridCamera, streaming, profile);
            }
#endif
        }

        private void Start()
        {
            EnsureDirectionalLight();

            // The procedural mesh is a diagnostic fallback only. Never cover
            // real streamed terrain with a synthetic world-sized preview.
            if (buildProceduralPreviewOnStart)
                BuildProceduralPreview();
        }

        [ContextMenu("Build Procedural Preview")]
        public void BuildProceduralPreview()
        {
            Transform previousPreview = transform.Find("REGNARIS Procedural Preview Tile");
            if (previousPreview != null)
            {
                if (Application.isPlaying) Destroy(previousPreview.gameObject);
                else DestroyImmediate(previousPreview.gameObject);
            }

            int resolution = Mathf.Clamp(previewResolution, 17, 257);
            if (((resolution - 1) & (resolution - 2)) != 0)
                resolution = 129;

            var samples = new float[resolution * resolution];
            for (int z = 0; z < resolution; z++)
            {
                for (int x = 0; x < resolution; x++)
                {
                    float nx = ((float)x / (resolution - 1) * 2f) - 1f;
                    float nz = ((float)z / (resolution - 1) * 2f) - 1f;
                    float mountainMass = Mathf.Exp(-((nx * nx) + (nz * nz)) * 3.8f);
                    float ridge = Mathf.Sin((nx * 4.7f) + Mathf.Cos(nz * 5.2f)) * 0.035f;
                    float detail = Mathf.Sin(nx * 17f) * Mathf.Cos(nz * 13f) * 0.012f;

                    samples[(z * resolution) + x] =
                        Mathf.Clamp01(0.12f + (mountainMass * 0.68f) + ridge + detail);
                }
            }

            var terrainObject = new GameObject("REGNARIS Procedural Preview Tile");
            terrainObject.transform.SetParent(transform, false);

            var view = terrainObject.AddComponent<TerrainTileView>();
            Mesh mesh = HeightTileMeshBuilder.Build(
                resolution,
                samples,
                previewTileSize,
                previewVerticalScale,
                new Vector3(-previewTileSize * 0.5f, 0f, -previewTileSize * 0.5f));

            view.SetMesh(mesh, runtimeTerrainMaterial, false);
            EnsureDirectionalLight();
            EnsureCamera();
        }

        private static Material CreatePreviewMaterial()
        {
            Shader shader = Shader.Find("Regnaris/WorldTerrain");
            if (shader == null) shader = Shader.Find("Universal Render Pipeline/Lit");
            if (shader == null) shader = Shader.Find("Standard");

            if (shader == null)
            {
                Debug.LogError("REGNARIS: no compatible terrain shader is available.");
                return null;
            }

            var material = new Material(shader)
            {
                name = "REGNARIS Preview Terrain Material"
            };

            Color color = new Color(0.31f, 0.43f, 0.30f, 1f);
            if (material.HasProperty("_BaseColor")) material.SetColor("_BaseColor", color);
            if (material.HasProperty("_Color")) material.SetColor("_Color", color);
            return material;
        }

        private static void EnsureDirectionalLight()
        {
            if (Object.FindAnyObjectByType<Light>() != null)
                return;

            var lightObject = new GameObject("REGNARIS Key Light");
            var light = lightObject.AddComponent<Light>();
            light.type = LightType.Directional;
            light.intensity = 1.1f;
            light.shadows = LightShadows.Soft;
            light.shadowStrength = 0.78f;
            light.shadowResolution = UnityEngine.Rendering.LightShadowResolution.Medium;
            lightObject.transform.rotation = Quaternion.Euler(48f, -32f, 0f);
        }

        private Camera EnsureCamera()
        {
            Camera camera = Camera.main;
            if (camera == null)
            {
                var cameraObject = new GameObject("REGNARIS Main Camera");
                cameraObject.tag = "MainCamera";
                camera = cameraObject.AddComponent<Camera>();
            }

            camera.clearFlags = CameraClearFlags.Skybox;

            HybridProjectionCamera hybrid = camera.GetComponent<HybridProjectionCamera>();
            if (hybrid == null)
                hybrid = camera.gameObject.AddComponent<HybridProjectionCamera>();

            // The global view must fit the complete Web Mercator world.
            // At high zoom, the camera reaches a local terrain-scale view.
            hybrid.Configure(
                Vector3.zero,
                0f,
                22000000f,
                250f);

            return camera;
        }

        private void OnDestroy()
        {
            if (runtimeTerrainMaterial != null)
            {
                if (Application.isPlaying)
                    Destroy(runtimeTerrainMaterial);
                else
                    DestroyImmediate(runtimeTerrainMaterial);
            }
        }
    }
}
