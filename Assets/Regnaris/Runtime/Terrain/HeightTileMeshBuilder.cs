using System;
using UnityEngine;
using UnityEngine.Rendering;

namespace Regnaris.Terrain
{
    public static class HeightTileMeshBuilder
    {
        public static Mesh Build(
            HeightTileData data,
            float tileSizeMetres,
            float verticalScale,
            Vector3 localOrigin)
        {
            if (data == null || !data.IsValid)
                throw new ArgumentException("Height tile data is missing or invalid.", nameof(data));

            return Build(
                data.Resolution,
                data.Samples,
                tileSizeMetres,
                verticalScale * data.SourceHeightScale,
                localOrigin);
        }

        public static Mesh Build(
            RuntimeHeightTileData data,
            float tileSizeMetres,
            float verticalScale,
            Vector3 localOrigin)
        {
            if (data == null || data.Samples == null ||
                data.Width < 2 || data.Height < 2 ||
                data.Samples.Length != data.Width * data.Height)
            {
                throw new ArgumentException("Runtime height tile data is invalid.", nameof(data));
            }

            if (data.Width != data.Height)
                throw new ArgumentException("Terrain mesh tiles must be square.", nameof(data));

            return Build(data.Width, data.Samples, tileSizeMetres, verticalScale, localOrigin);
        }

        public static Mesh Build(
            int resolution,
            float[] samples,
            float tileSizeMetres,
            float verticalScale,
            Vector3 localOrigin)
        {
            if (resolution < 2)
                throw new ArgumentOutOfRangeException(nameof(resolution));
            if (samples == null || samples.Length != resolution * resolution)
                throw new ArgumentException("Sample count must equal resolution squared.", nameof(samples));
            if (!IsFinite(tileSizeMetres) || tileSizeMetres <= 0f)
                throw new ArgumentOutOfRangeException(nameof(tileSizeMetres));
            if (!IsFinite(verticalScale))
                throw new ArgumentOutOfRangeException(nameof(verticalScale));

            int vertexCount = resolution * resolution;
            var vertices = new Vector3[vertexCount];
            var uv = new Vector2[vertexCount];
            float spacing = tileSizeMetres / (resolution - 1);

            for (int z = 0; z < resolution; z++)
            {
                for (int x = 0; x < resolution; x++)
                {
                    int vertexIndex = (z * resolution) + x;
                    int rasterIndex = ((resolution - 1 - z) * resolution) + x;
                    float sample = samples[rasterIndex];
                    float elevation = IsFinite(sample) ? sample * verticalScale : 0f;

                    vertices[vertexIndex] = localOrigin + new Vector3(
                        x * spacing,
                        elevation,
                        z * spacing);

                    uv[vertexIndex] = new Vector2(
                        (float)x / (resolution - 1),
                        (float)z / (resolution - 1));
                }
            }

            int quadCount = (resolution - 1) * (resolution - 1);
            var triangles = new System.Collections.Generic.List<int>(quadCount * 6);

            for (int z = 0; z < resolution - 1; z++)
            {
                for (int x = 0; x < resolution - 1; x++)
                {
                    int lowerLeft = (z * resolution) + x;
                    int lowerRight = lowerLeft + 1;
                    int upperLeft = lowerLeft + resolution;
                    int upperRight = upperLeft + 1;

                    int southRow = resolution - 1 - z;
                    int northRow = southRow - 1;
                    int southLeftSample = (southRow * resolution) + x;
                    int southRightSample = southLeftSample + 1;
                    int northLeftSample = (northRow * resolution) + x;
                    int northRightSample = northLeftSample + 1;

                    if (!IsFinite(samples[southLeftSample]) ||
                        !IsFinite(samples[southRightSample]) ||
                        !IsFinite(samples[northLeftSample]) ||
                        !IsFinite(samples[northRightSample]))
                    {
                        continue;
                    }

                    // XZ terrain uses +Y as up. With Unity's left-handed
                    // world convention, north ( +Z ) then east ( +X ) produces
                    // an upward-facing normal. Keep this winding: reversing it
                    // makes every terrain face point down and URP culls the land.
                    triangles.Add(lowerLeft);
                    triangles.Add(upperLeft);
                    triangles.Add(lowerRight);
                    triangles.Add(lowerRight);
                    triangles.Add(upperLeft);
                    triangles.Add(upperRight);
                }
            }

            var mesh = new Mesh
            {
                name = "REGNARIS Height Tile",
                indexFormat = vertexCount > 65535 ? IndexFormat.UInt32 : IndexFormat.UInt16
            };

            mesh.vertices = vertices;
            mesh.uv = uv;
            mesh.SetTriangles(triangles.ToArray(), 0, true);
            mesh.RecalculateNormals();
            mesh.RecalculateBounds();
            return mesh;
        }

        private static bool IsFinite(float value) =>
            !float.IsNaN(value) && !float.IsInfinity(value);
    }
}
