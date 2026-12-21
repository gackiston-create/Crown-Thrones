using System;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;

namespace Regnaris.Editor
{
    public static class RegnarisProjectSetup
    {
        private const string SettingsFolder = "Assets/Regnaris/Settings";
        private const string RendererPath = SettingsFolder + "/Regnaris_UniversalRenderer.asset";
        private const string PipelinePath = SettingsFolder + "/Regnaris_URP.asset";

        private static void ConfigurePbrTextureImporter(string path, bool srgb, bool normalMap = false)
        {
            TextureImporter importer = AssetImporter.GetAtPath(path) as TextureImporter;
            if (importer == null) return;
            TextureImporterType targetType = normalMap ? TextureImporterType.NormalMap : TextureImporterType.Default;
            bool changed = importer.sRGBTexture != (normalMap ? false : srgb) ||
                           importer.textureType != targetType ||
                           importer.wrapMode != TextureWrapMode.Repeat ||
                           importer.filterMode != FilterMode.Trilinear;
            importer.textureType = targetType;
            importer.sRGBTexture = normalMap ? false : srgb;
            importer.wrapMode = TextureWrapMode.Repeat;
            importer.filterMode = FilterMode.Trilinear;
            importer.anisoLevel = 4;
            importer.maxTextureSize = 1024;
            importer.textureCompression = TextureImporterCompression.Compressed;
            if (changed) importer.SaveAndReimport();
        }

        public static void ConfigureCc0TerrainTextures(Material material)
        {
            const string root = "Assets/Regnaris/Art/CC0/";
            ConfigurePbrTextureImporter(root + "PolyHaven/rock_albedo.jpg", true);
            ConfigurePbrTextureImporter(root + "PolyHaven/rock_roughness.jpg", false);
            ConfigurePbrTextureImporter(root + "PolyHaven/rock_albedo.png", true);
            ConfigurePbrTextureImporter(root + "PolyHaven/rock_roughness.png", false);
            ConfigurePbrTextureImporter(root + "PolyHaven/rock_normal.jpg", false, true);
            ConfigurePbrTextureImporter(root + "PolyHaven/rock_normal.png", false, true);
            ConfigurePbrTextureImporter(root + "ambientCG/ground_albedo.jpg", true);
            ConfigurePbrTextureImporter(root + "ambientCG/ground_roughness.jpg", false);
            ConfigurePbrTextureImporter(root + "ambientCG/ground_albedo.png", true);
            ConfigurePbrTextureImporter(root + "ambientCG/ground_roughness.png", false);
            ConfigurePbrTextureImporter(root + "ambientCG/ground_normal.jpg", false, true);
            ConfigurePbrTextureImporter(root + "ambientCG/ground_normal.png", false, true);
            Texture2D rockAlbedo = AssetDatabase.LoadAssetAtPath<Texture2D>(root + "PolyHaven/rock_albedo.jpg");
            Texture2D rockRoughness = AssetDatabase.LoadAssetAtPath<Texture2D>(root + "PolyHaven/rock_roughness.jpg");
            Texture2D rockNormal = AssetDatabase.LoadAssetAtPath<Texture2D>(root + "PolyHaven/rock_normal.jpg");
            Texture2D groundAlbedo = AssetDatabase.LoadAssetAtPath<Texture2D>(root + "ambientCG/ground_albedo.jpg");
            Texture2D groundRoughness = AssetDatabase.LoadAssetAtPath<Texture2D>(root + "ambientCG/ground_roughness.jpg");
            Texture2D groundNormal = AssetDatabase.LoadAssetAtPath<Texture2D>(root + "ambientCG/ground_normal.jpg");
            if (rockAlbedo == null) rockAlbedo = AssetDatabase.LoadAssetAtPath<Texture2D>(root + "PolyHaven/rock_albedo.png");
            if (rockRoughness == null) rockRoughness = AssetDatabase.LoadAssetAtPath<Texture2D>(root + "PolyHaven/rock_roughness.png");
            if (rockNormal == null) rockNormal = AssetDatabase.LoadAssetAtPath<Texture2D>(root + "PolyHaven/rock_normal.png");
            if (groundAlbedo == null) groundAlbedo = AssetDatabase.LoadAssetAtPath<Texture2D>(root + "ambientCG/ground_albedo.png");
            if (groundRoughness == null) groundRoughness = AssetDatabase.LoadAssetAtPath<Texture2D>(root + "ambientCG/ground_roughness.png");
            if (groundNormal == null) groundNormal = AssetDatabase.LoadAssetAtPath<Texture2D>(root + "ambientCG/ground_normal.png");
            bool hasAny = rockAlbedo != null || rockRoughness != null ||
                          groundAlbedo != null || groundRoughness != null ||
                          rockNormal != null || groundNormal != null;
            if (!hasAny)
            {
                Debug.LogWarning("REGNARIS: no CC0 PBR maps available; using procedural terrain fallback.");
                return;
            }
            if (rockAlbedo != null) material.SetTexture("_RockAlbedo", rockAlbedo);
            if (rockRoughness != null) material.SetTexture("_RockRoughness", rockRoughness);
            if (groundAlbedo != null) material.SetTexture("_GroundAlbedo", groundAlbedo);
            if (groundRoughness != null) material.SetTexture("_GroundRoughness", groundRoughness);
            if (rockNormal != null) material.SetTexture("_RockNormal", rockNormal);
            if (groundNormal != null) material.SetTexture("_GroundNormal", groundNormal);
            material.SetFloat("_PbrTextureScale", 0.0010f);
            int normalMapCount = (rockNormal != null ? 1 : 0) + (groundNormal != null ? 1 : 0);
            material.SetFloat("_PbrNormalStrength", normalMapCount == 2 ? 0.34f : normalMapCount == 1 ? 0.22f : 0.0f);
            material.SetFloat("_PbrTextureStrength",
                rockAlbedo != null && groundAlbedo != null ? 0.62f : 0.32f);
            EditorUtility.SetDirty(material);
            Debug.Log("REGNARIS: CC0 PBR maps assigned. albedo=" + (rockAlbedo != null || groundAlbedo != null) +
                ", roughness=" + (rockRoughness != null || groundRoughness != null) +
                ", normal=" + normalMapCount + "/2.");
        }

        private static void ConfigureNewInputSystem()
        {
            // The PlayerSettings asset is not guaranteed to exist in a fresh
            // cloud checkout. Set the serialized PlayerSettings value through
            // Unity's API instead of loading ProjectSettings/ProjectSettings.asset.
#pragma warning disable CS0618
            PlayerSettings.SetPropertyInt(
                "activeInputHandler",
                1,
                BuildTargetGroup.Unknown);
#pragma warning restore CS0618
        }

        private static void SetBool(SerializedObject asset, string name, bool value)
        {
            SerializedProperty property = asset.FindProperty(name);
            if (property != null && property.propertyType == SerializedPropertyType.Boolean) property.boolValue = value;
        }

        private static void SetInt(SerializedObject asset, string name, int value)
        {
            SerializedProperty property = asset.FindProperty(name);
            if (property != null && property.propertyType == SerializedPropertyType.Integer) property.intValue = value;
        }

        private static void SetFloat(SerializedObject asset, string name, float value)
        {
            SerializedProperty property = asset.FindProperty(name);
            if (property != null && property.propertyType == SerializedPropertyType.Float) property.floatValue = value;
        }

        private static void ApplyMobilePipelineSettings(RenderPipelineAsset pipeline)
        {
            var asset = new SerializedObject(pipeline);
            SetBool(asset, "m_MainLightShadowsSupported", true);
            SetBool(asset, "m_AdditionalLightShadowsSupported", false);
            SetBool(asset, "m_SupportsHDR", false);
            SetBool(asset, "m_SupportsTerrainHoles", false);
            SetBool(asset, "m_RequireDepthTexture", true);
            SetInt(asset, "m_MSAA", 4);
            SetInt(asset, "m_MainLightShadowmapResolution", 2048);
            SetInt(asset, "m_ShadowCascadeCount", 2);
            SetFloat(asset, "m_ShadowDistance", 100000f);
            SetFloat(asset, "m_RenderScale", 1f);
            asset.ApplyModifiedPropertiesWithoutUndo();
        }

        [MenuItem("REGNARIS/Setup/Configure URP for Mobile")]
        public static void ConfigureUrpForMobile()
        {
            ColorSpace originalColorSpace = PlayerSettings.colorSpace;
            if (originalColorSpace != ColorSpace.Linear)
                Debug.LogWarning("REGNARIS color space was " + originalColorSpace + "; switching project to Linear for physically consistent lighting.");
            PlayerSettings.colorSpace = ColorSpace.Linear;
            Debug.Log("REGNARIS color space diagnostic: before=" + originalColorSpace +
                ", after=" + PlayerSettings.colorSpace + ".");

            Directory.CreateDirectory(SettingsFolder);
            AssetDatabase.Refresh();
            ConfigureNewInputSystem();

            Type rendererType = Type.GetType(
                "UnityEngine.Rendering.Universal.UniversalRendererData, Unity.RenderPipelines.Universal.Runtime");
            Type pipelineType = Type.GetType(
                "UnityEngine.Rendering.Universal.UniversalRenderPipelineAsset, Unity.RenderPipelines.Universal.Runtime");

            if (rendererType == null || pipelineType == null)
                throw new InvalidOperationException("URP 17.7 could not be loaded. Check Packages/manifest.json.");

            ScriptableObject rendererData =
                AssetDatabase.LoadAssetAtPath<ScriptableObject>(RendererPath);

            if (rendererData == null)
            {
                rendererData = ScriptableObject.CreateInstance(rendererType);
                rendererData.name = "REGNARIS Universal Renderer";
                AssetDatabase.CreateAsset(rendererData, RendererPath);
            }

            RenderPipelineAsset pipeline =
                AssetDatabase.LoadAssetAtPath<RenderPipelineAsset>(PipelinePath);

            if (pipeline == null)
            {
                MethodInfo createMethod = pipelineType
                    .GetMethods(BindingFlags.Public | BindingFlags.Static)
                    .FirstOrDefault(method =>
                    {
                        if (method.Name != "Create") return false;
                        ParameterInfo[] parameters = method.GetParameters();
                        return parameters.Length == 1 &&
                               parameters[0].ParameterType.IsInstanceOfType(rendererData);
                    });

                if (createMethod != null)
                    pipeline = createMethod.Invoke(null, new object[] { rendererData }) as RenderPipelineAsset;

                if (pipeline == null)
                {
                    pipeline = ScriptableObject.CreateInstance(pipelineType) as RenderPipelineAsset;
                    if (pipeline == null)
                        throw new InvalidOperationException("Could not create the URP pipeline asset.");

                    var serializedPipeline = new SerializedObject(pipeline);
                    SerializedProperty rendererList =
                        serializedPipeline.FindProperty("m_RendererDataList");

                    if (rendererList == null)
                        throw new InvalidOperationException("URP renderer list was not found.");

                    rendererList.arraySize = 1;
                    rendererList.GetArrayElementAtIndex(0).objectReferenceValue = rendererData;
                    serializedPipeline.ApplyModifiedPropertiesWithoutUndo();
                }

                pipeline.name = "REGNARIS URP";
                AssetDatabase.CreateAsset(pipeline, PipelinePath);
            }

            ApplyMobilePipelineSettings(pipeline);
            GraphicsSettings.defaultRenderPipeline = pipeline;
            int previousQuality = QualitySettings.GetQualityLevel();

            try
            {
                for (int index = 0; index < QualitySettings.names.Length; index++)
                {
                    QualitySettings.SetQualityLevel(index, false);
                    QualitySettings.renderPipeline = pipeline;
                }
            }
            finally
            {
                QualitySettings.SetQualityLevel(previousQuality, false);
            }

            EditorUtility.SetDirty(pipeline);
            AssetDatabase.SaveAssets();
            AssetDatabase.Refresh();
            Debug.Log("REGNARIS: URP assigned in Graphics and all quality levels.");
        }
    }
}
