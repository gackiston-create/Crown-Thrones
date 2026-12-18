using System;
using System.IO;
using Regnaris.Bootstrap;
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

        [MenuItem("REGNARIS/Setup/Generate Startup Scene")]
        public static void GenerateStartupScene()
        {
            EnsureStartupScene(true);
        }

        public static void BuildAndroid()
        {
            EnsureStartupScene(false);
            RegnarisProjectSetup.ConfigureUrpForMobile();

            EditorUserBuildSettings.SwitchActiveBuildTarget(
                BuildTargetGroup.Android,
                BuildTarget.Android);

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

            string outputPath = Environment.GetEnvironmentVariable("REGNARIS_BUILD_PATH");
            if (string.IsNullOrWhiteSpace(outputPath))
                outputPath = "Builds/Android/REGNARIS-development.apk";

            Directory.CreateDirectory(Path.GetDirectoryName(outputPath) ?? "Builds/Android");

            var options = new BuildPlayerOptions
            {
                scenes = new[] { StartupScenePath },
                locationPathName = outputPath,
                target = BuildTarget.Android,
                options = BuildOptions.StrictMode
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
            if (!forceRegenerate && File.Exists(StartupScenePath))
            {
                EnsureBuildSettings();
                return;
            }

            string folder = Path.GetDirectoryName(StartupScenePath);
            if (!Directory.Exists(folder))
                Directory.CreateDirectory(folder);

            Scene scene = EditorSceneManager.NewScene(
                NewSceneSetup.EmptyScene,
                NewSceneMode.Single);

            var worldRoot = new GameObject("REGNARIS World");
            worldRoot.AddComponent<RegnarisWorldBootstrap>();

            EditorSceneManager.SaveScene(scene, StartupScenePath);
            EnsureBuildSettings();
            AssetDatabase.SaveAssets();
            AssetDatabase.Refresh();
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
