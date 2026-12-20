using UnityEditor;
using UnityEngine;

namespace Regnaris.Editor
{
    /// <summary>
    /// Enforces the project's measured rendering color space before scenes,
    /// previews or player builds are produced.
    /// </summary>
    [InitializeOnLoad]
    internal static class RegnarisColorSpaceInitializer
    {
        static RegnarisColorSpaceInitializer()
        {
            EditorApplication.delayCall += EnforceLinearColorSpace;
        }

        private static void EnforceLinearColorSpace()
        {
            if (PlayerSettings.colorSpace != ColorSpace.Linear)
            {
                PlayerSettings.colorSpace = ColorSpace.Linear;
                Debug.Log("REGNARIS_COLOR_SPACE_SET=Linear");
            }
            else
            {
                Debug.Log("REGNARIS_COLOR_SPACE=Linear");
            }
        }
    }
}
