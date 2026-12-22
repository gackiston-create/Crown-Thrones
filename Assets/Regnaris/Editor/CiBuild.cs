using System;
using System.IO;
using Regnaris.Bootstrap;
using Regnaris.Streaming;
using Regnaris.Terrain;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;

namespace Regnaris.Editor
{
    public static class CiBuild
    {
        public const string StartupScenePath = "Assets/Regnaris/Scenes/REGNARIS_Startup.unity";
        private const string SettingsFolder = "Assets/Regnaris/Settings";
        private const string TerrainShaderPath = "Assets/Regnaris/Runtime/Rendering/WorldTerrain.shader";
        private const string WaterShaderPath = "Assets/Regnaris/Runtime/Rendering/WorldWater.shader";
        private const string TerrainMaterialPath = SettingsFolder + "/REGNARIS_WorldTerrain.mat";
        private const string WaterMaterialPath = SettingsFolder + "/REGNARIS_WorldWater.mat";
        private const string BathymetricWaterShaderPath =
            "Assets/Regnaris/Runtime/Rendering/WorldWaterBathymetric.shader";
        private const string BathymetricWaterMaterialPath =
            "Assets/Regnaris/Resources/REGNARIS_BathymetricWater.mat";

        [MenuItem("REGNARIS/Setup/Generate Startup Scene")]
        public static void GenerateStartupScene()
        {
            EnsureStartupScene(true);
        }

        /// <summary>
        /// UBA pre-export hook. Select this method in the Android build target's
        /// Advanced Settings > Script Hooks > Pre-Export Method field.
        /// It prepares a deterministic startup scene and Android player settings
        /// before Unity Build Automation exports the project.
        /// </summary>
        public static void PrepareForUnityBuildAutomation()
        {
            EnsureStartupScene(false);
            RegnarisProjectSetup.ConfigureUrpForMobile();

            EditorUserBuildSettings.SwitchActiveBuildTarget(
                BuildTargetGroup.Android,
                BuildTarget.Android);
            EditorUserBuildSettings.buildAppBundle = false;

            PlayerSettings.productName = "REGNARIS";
            PlayerSettings.companyName = "Lazy Software";
            PlayerSettings.SetApplicationIdentifier(
                BuildTargetGroup.Android,
                "com.lazysoftware.regnaris");
            PlayerSettings.defaultInterfaceOrientation = UIOrientation.LandscapeLeft;
            PlayerSettings.SetScriptingBackend(
                BuildTargetGroup.Android,
                ScriptingImplementation.IL2CPP);
            PlayerSettings.Android.targetArchitectures = AndroidArchitecture.ARM64;
        }

        public static void BuildAndroid()
        {
            PrepareForUnityBuildAutomation();

            string outputPath = Environment.GetEnvironmentVariable("REGNARIS_BUILD_PATH");
            if (string.IsNullOrWhiteSpace(outputPath))
                outputPath = "Builds/Android/REGNARIS-development.apk";

            Directory.CreateDirectory(Path.GetDirectoryName(outputPath) ?? "Builds/Android");

            var options = new BuildPlayerOptions
            {
                scenes = new[] { StartupScenePath },
                locationPathName = outputPath,
                target = BuildTarget.Android,
                options = BuildOptions.StrictMode | BuildOptions.Development
            };

            BuildReport report = BuildPipeline.BuildPlayer(options);
            if (report.summary.result != BuildResult.Succeeded)
            {
                throw new InvalidOperationException(
                    "Android build failed: " + report.summary.result +
                    ". Check the Unity build log for compiler and platform errors.");
            }

            Debug.Log(
                "REGNARIS Android build succeeded. Size: " +
                report.summary.totalSize + " bytes. Output: " + outputPath);
        }

        private static void EnsureStartupScene(bool forceRegenerate)
        {
            Directory.CreateDirectory(Path.GetDirectoryName(StartupScenePath) ?? "Assets/Regnaris/Scenes");
            Directory.CreateDirectory(SettingsFolder);
            AssetDatabase.Refresh();

            // Keep explicit material references in the generated scene. Shader.Find
            // alone does not guarantee that Unity includes a shader in a Player build.
            Material terrainMaterial = EnsureMaterialAsset(
                TerrainMaterialPath,
                TerrainShaderPath,
                "REGNARIS World Terrain");
            Material waterMaterial = EnsureMaterialAsset(
                WaterMaterialPath,
                WaterShaderPath,
                "REGNARIS World Water");
            Material bathymetricWaterMaterial = EnsureMaterialAsset(
                BathymetricWaterMaterialPath,
                BathymetricWaterShaderPath,
                "REGNARIS Bathymetric Water");
            RegnarisProjectSetup.ConfigureCc0TerrainTextures(terrainMaterial);

            Scene scene;
            GameObject worldRoot;

            if (!forceRegenerate && File.Exists(StartupScenePath))
            {
                scene = EditorSceneManager.OpenScene(
                    StartupScenePath,
                    OpenSceneMode.Single);
                worldRoot = GameObject.Find("REGNARIS World");
                if (worldRoot == null)
                    worldRoot = new GameObject("REGNARIS World");
            }
            else
            {
                scene = EditorSceneManager.NewScene(
                    NewSceneSetup.EmptyScene,
                    NewSceneMode.Single);
                worldRoot = new GameObject("REGNARIS World");
            }

            RegnarisWorldBootstrap bootstrap =
                worldRoot.GetComponent<RegnarisWorldBootstrap>();
            if (bootstrap == null)
                bootstrap = worldRoot.AddComponent<RegnarisWorldBootstrap>();

            TerrainTileStreamingController streaming =
                worldRoot.GetComponent<TerrainTileStreamingController>();
            if (streaming == null)
                streaming = worldRoot.AddComponent<TerrainTileStreamingController>();

            SetMaterialReference(bootstrap, "terrainMaterialAsset", terrainMaterial);
            SetMaterialReference(streaming, "waterMaterialAsset", waterMaterial);
            SetMaterialReference(streaming, "bathymetricWaterMaterialAsset", bathymetricWaterMaterial);
            SetBooleanValue(streaming, "useBathymetricWater", true);

            EditorSceneManager.SaveScene(scene, StartupScenePath);
            EnsureBuildSettings();
            AssetDatabase.SaveAssets();
            AssetDatabase.Refresh();
        }

        private static Material EnsureMaterialAsset(
            string materialPath,
            string shaderPath,
            string materialName)
        {
            Shader shader = AssetDatabase.LoadAssetAtPath<Shader>(shaderPath);
            if (shader == null)
                throw new InvalidOperationException(
                    "Required REGNARIS shader was not found: " + shaderPath);

            Material material = AssetDatabase.LoadAssetAtPath<Material>(materialPath);
            if (material == null)
            {
                material = new Material(shader)
                {
                    name = materialName
                };
                AssetDatabase.CreateAsset(material, materialPath);
            }
            else if (material.shader != shader)
            {
                material.shader = shader;
                EditorUtility.SetDirty(material);
            }

            return material;
        }

        private static void SetMaterialReference(
            UnityEngine.Object target,
            string propertyName,
            Material material)
        {
            var serializedTarget = new SerializedObject(target);
            SerializedProperty property = serializedTarget.FindProperty(propertyName);
            if (property == null)
                throw new InvalidOperationException(
                    "Serialized material field was not found: " + propertyName);

            property.objectReferenceValue = material;
            serializedTarget.ApplyModifiedPropertiesWithoutUndo();
            EditorUtility.SetDirty(target);
        }

        private static void SetBooleanValue(
            UnityEngine.Object target,
            string propertyName,
            bool value)
        {
            var serializedTarget = new SerializedObject(target);
            SerializedProperty property = serializedTarget.FindProperty(propertyName);
            if (property == null)
                throw new InvalidOperationException(
                    "Serialized boolean field was not found: " + propertyName);

            property.boolValue = value;
            serializedTarget.ApplyModifiedPropertiesWithoutUndo();
            EditorUtility.SetDirty(target);
        }

        private static void EnsureBuildSettings()
        {
            EditorBuildSettings.scenes = new[]
            {
                new EditorBuildSettingsScene(StartupScenePath, true)
            };
        }
    }
}
