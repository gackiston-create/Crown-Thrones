using System;
using UnityEngine;

namespace Regnaris.Terrain
{
    /// <summary>
    /// Builds a compact, bilinearly sampled height field for the bathymetric
    /// water pass. Sampling a texture per fragment avoids exposing the terrain
    /// mesh's triangle diagonals in the ocean depth gradient.
    /// </summary>
    public static class BathymetricWaterHeightTexture
    {
        public const int MaximumResolution = 257;

        public static Texture2D Create(Mesh mesh, float verticalScale)
        {
            if (mesh == null) throw new ArgumentNullException(nameof(mesh));
            if (verticalScale <= 0f || float.IsNaN(verticalScale) || float.IsInfinity(verticalScale))
                throw new ArgumentOutOfRangeException(nameof(verticalScale));

            Vector3[] vertices = mesh.vertices;
            int sourceResolution = Mathf.RoundToInt(Mathf.Sqrt(vertices.Length));
            if (sourceResolution < 2 || sourceResolution * sourceResolution != vertices.Length)
                throw new ArgumentException("Bathymetric mesh must use a square height grid.", nameof(mesh));

            int resolution = Mathf.Min(sourceResolution, MaximumResolution);
            var heights = new float[resolution * resolution];
            float scale = (sourceResolution - 1f) / (resolution - 1f);

            for (int y = 0; y < resolution; y++)
            {
                float sy = y * scale;
                int y0 = Mathf.FloorToInt(sy);
                int y1 = Mathf.Min(y0 + 1, sourceResolution - 1);
                float fy = sy - y0;
                for (int x = 0; x < resolution; x++)
                {
                    float sx = x * scale;
                    int x0 = Mathf.FloorToInt(sx);
                    int x1 = Mathf.Min(x0 + 1, sourceResolution - 1);
                    float fx = sx - x0;
                    float a = vertices[y0 * sourceResolution + x0].y / verticalScale;
                    float b = vertices[y0 * sourceResolution + x1].y / verticalScale;
                    float c = vertices[y1 * sourceResolution + x0].y / verticalScale;
                    float d = vertices[y1 * sourceResolution + x1].y / verticalScale;
                    float top = Mathf.Lerp(a, b, fx);
                    float bottom = Mathf.Lerp(c, d, fx);
                    heights[y * resolution + x] = Mathf.Lerp(top, bottom, fy);
                }
            }

            var texture = new Texture2D(resolution, resolution, TextureFormat.RFloat, false, true)
            {
                name = "REGNARIS Bathymetric Height " + resolution,
                filterMode = FilterMode.Bilinear,
                wrapMode = TextureWrapMode.Clamp,
                anisoLevel = 1
            };
            texture.SetPixelData(heights, 0);
            texture.Apply(false, true);
            return texture;
        }
    }

    /// <summary>Owns the per-tile height texture and releases it with its water object.</summary>
    public sealed class BathymetricWaterHeightTextureOwner : MonoBehaviour
    {
        private Texture2D ownedTexture;

        public void Set(Texture2D texture) => ownedTexture = texture;

        private void OnDestroy()
        {
            if (ownedTexture == null) return;
            if (Application.isPlaying) Destroy(ownedTexture);
            else DestroyImmediate(ownedTexture);
            ownedTexture = null;
        }
    }
}
