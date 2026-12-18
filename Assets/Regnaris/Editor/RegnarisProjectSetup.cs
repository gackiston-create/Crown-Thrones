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

        private static void ConfigureNewInputSystem()
        {
            UnityEngine.Object[] playerSettingsAssets =
                AssetDatabase.LoadAllAssetsAtPath("ProjectSettings/ProjectSettings.asset");

            if (playerSettingsAssets == null || playerSettingsAssets.Length == 0)
                throw new InvalidOperationException("Unity Player Settings asset could not be loaded.");

            var serializedSettings = new SerializedObject(playerSettingsAssets[0]);
            SerializedProperty activeInputHandler =
                serializedSettings.FindProperty("activeInputHandler");

            if (activeInputHandler == null)
                throw new InvalidOperationException(
                    "The activeInputHandler Player Settings property was not found.");

            // 0 = Legacy Input Manager, 1 = Input System package, 2 = Both.
            activeInputHandler.intValue = 1;
            serializedSettings.ApplyModifiedPropertiesWithoutUndo();
        }

        [MenuItem("REGNARIS/Setup/Configure URP for Mobile")]
        public static void ConfigureUrpForMobile()
        {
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
