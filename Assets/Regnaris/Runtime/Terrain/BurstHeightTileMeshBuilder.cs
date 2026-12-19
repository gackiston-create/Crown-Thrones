using System;
using System.Collections.Generic;
using Unity.Burst;
using Unity.Collections;
using Unity.Jobs;
using Unity.Mathematics;
using UnityEngine;
using UnityEngine.Rendering;

namespace Regnaris.Terrain
{
    /// <summary>
    /// Owns the native buffers for one asynchronous Burst mesh build.
    /// Call Complete when the tile is ready to be uploaded to a Unity Mesh.
    /// Dispose safely completes outstanding work and releases every native allocation.
    /// </summary>
    public sealed class HeightTileMeshBuildRequest : IDisposable
    {
        private NativeArray<float> heightSamples;
        private NativeArray<float3> positions;
        private NativeArray<float2> textureCoordinates;
        private JobHandle jobHandle;
        private readonly int resolution;
        private readonly string meshName;
        private bool disposed;
        private bool completed;

        internal HeightTileMeshBuildRequest(
            NativeArray<float> sourceHeights,
            NativeArray<float3> vertexPositions,
            NativeArray<float2> uv,
            JobHandle handle,
            int tileResolution,
            string outputMeshName)
        {
            heightSamples = sourceHeights;
            positions = vertexPositions;
            textureCoordinates = uv;
            jobHandle = handle;
            resolution = tileResolution;
            meshName = outputMeshName;
        }

        public bool IsCompleted => completed || disposed || jobHandle.IsCompleted;

        public Mesh Complete()
        {
            if (disposed)
                throw new ObjectDisposedException(nameof(HeightTileMeshBuildRequest));
            if (completed)
                throw new InvalidOperationException("This mesh request has already been completed.");

            jobHandle.Complete();

            try
            {
                var managedPositions = new Vector3[positions.Length];
                var managedUv = new Vector2[textureCoordinates.Length];

                for (int i = 0; i < positions.Length; i++)
                {
                    float3 position = positions[i];
                    float2 uv = textureCoordinates[i];

                    managedPositions[i] = new Vector3(position.x, position.y, position.z);
                    managedUv[i] = new Vector2(uv.x, uv.y);
                }

                int vertexCount = resolution * resolution;
                int quadCount = (resolution - 1) * (resolution - 1);
                var triangles = new List<int>(quadCount * 6);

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

                        if (!IsFinite(heightSamples[southLeftSample]) ||
                            !IsFinite(heightSamples[southRightSample]) ||
                            !IsFinite(heightSamples[northLeftSample]) ||
                            !IsFinite(heightSamples[northRightSample]))
                        {
                            continue;
                        }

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
                    name = meshName,
                    indexFormat = vertexCount > 65535
                        ? IndexFormat.UInt32
                        : IndexFormat.UInt16
                };

                mesh.vertices = managedPositions;
                mesh.uv = managedUv;
                mesh.SetTriangles(triangles.ToArray(), 0, true);
                mesh.normals = BuildGridNormals(managedPositions, heightSamples, resolution);
                mesh.RecalculateBounds();
                return mesh;
            }
            finally
            {
                completed = true;
                DisposeNativeBuffers();
            }
        }

        public void Dispose()
        {
            if (disposed)
                return;

            if (!completed)
                jobHandle.Complete();

            DisposeNativeBuffers();
            disposed = true;
        }

        private void DisposeNativeBuffers()
        {
            if (heightSamples.IsCreated) heightSamples.Dispose();
            if (positions.IsCreated) positions.Dispose();
            if (textureCoordinates.IsCreated) textureCoordinates.Dispose();
        }

        private static Vector3[] BuildGridNormals(
            Vector3[] vertexPositions,
            NativeArray<float> sourceHeights,
            int gridResolution)
        {
            var normals = new Vector3[vertexPositions.Length];

            for (int z = 0; z < gridResolution; z++)
            {
                for (int x = 0; x < gridResolution; x++)
                {
                    int vertexIndex = (z * gridResolution) + x;
                    if (!IsFinite(sourceHeights[((gridResolution - 1 - z) * gridResolution) + x]))
                    {
                        normals[vertexIndex] = Vector3.up;
                        continue;
                    }

                    Vector3 tangentX = GetGridTangent(
                        vertexPositions, sourceHeights, gridResolution, x, z, true);
                    Vector3 tangentZ = GetGridTangent(
                        vertexPositions, sourceHeights, gridResolution, x, z, false);
                    Vector3 normal = Vector3.Cross(tangentZ, tangentX);

                    if (normal.sqrMagnitude < 1e-12f)
                        normal = Vector3.up;
                    else
                    {
                        normal.Normalize();
                        if (normal.y < 0f)
                            normal = -normal;
                    }

                    normals[vertexIndex] = normal;
                }
            }

            return normals;
        }

        // Use central differences in the interior and second-order one-sided
        // differences at tile edges. This avoids the edge-normal bias introduced
        // by triangle-count-based RecalculateNormals and makes adjacent tiles
        // agree much more closely when their shared edge samples match.
        private static Vector3 GetGridTangent(
            Vector3[] positions,
            NativeArray<float> sourceHeights,
            int resolution,
            int x,
            int z,
            bool alongX)
        {
            int coordinate = alongX ? x : z;
            int previous = coordinate - 1;
            int next = coordinate + 1;
            int limit = resolution - 1;
            int centerIndex = (z * resolution) + x;
            Vector3 center = positions[centerIndex];

            // A five-point derivative suppresses one-sample DEM noise while
            // retaining the real large-scale slope. Use one-sided five-point
            // stencils at the tile edge so the normal remains well-defined.
            if (coordinate >= 2 && coordinate <= limit - 2)
            {
                if (IsAxisSampleFinite(sourceHeights, resolution, x, z, alongX, -2) &&
                    IsAxisSampleFinite(sourceHeights, resolution, x, z, alongX, -1) &&
                    IsAxisSampleFinite(sourceHeights, resolution, x, z, alongX, 1) &&
                    IsAxisSampleFinite(sourceHeights, resolution, x, z, alongX, 2))
                {
                    Vector3 pMinus2 = GetAxisPosition(positions, resolution, x, z, alongX, -2);
                    Vector3 pMinus1 = GetAxisPosition(positions, resolution, x, z, alongX, -1);
                    Vector3 pPlus1 = GetAxisPosition(positions, resolution, x, z, alongX, 1);
                    Vector3 pPlus2 = GetAxisPosition(positions, resolution, x, z, alongX, 2);
                    return (pMinus2 - 8f * pMinus1 + 8f * pPlus1 - pPlus2) / 12f;
                }
            }
            else if (coordinate == 0 && limit >= 4)
            {
                if (IsAxisSampleFinite(sourceHeights, resolution, x, z, alongX, 1) &&
                    IsAxisSampleFinite(sourceHeights, resolution, x, z, alongX, 2) &&
                    IsAxisSampleFinite(sourceHeights, resolution, x, z, alongX, 3) &&
                    IsAxisSampleFinite(sourceHeights, resolution, x, z, alongX, 4))
                {
                    Vector3 p1 = GetAxisPosition(positions, resolution, x, z, alongX, 1);
                    Vector3 p2 = GetAxisPosition(positions, resolution, x, z, alongX, 2);
                    Vector3 p3 = GetAxisPosition(positions, resolution, x, z, alongX, 3);
                    Vector3 p4 = GetAxisPosition(positions, resolution, x, z, alongX, 4);
                    return (-25f * center + 48f * p1 - 36f * p2 + 16f * p3 - 3f * p4) / 12f;
                }
            }
            else if (coordinate == 1 && limit >= 4)
            {
                if (IsAxisSampleFinite(sourceHeights, resolution, x, z, alongX, -1) &&
                    IsAxisSampleFinite(sourceHeights, resolution, x, z, alongX, 1) &&
                    IsAxisSampleFinite(sourceHeights, resolution, x, z, alongX, 2) &&
                    IsAxisSampleFinite(sourceHeights, resolution, x, z, alongX, 3))
                {
                    Vector3 pMinus1 = GetAxisPosition(positions, resolution, x, z, alongX, -1);
                    Vector3 pPlus1 = GetAxisPosition(positions, resolution, x, z, alongX, 1);
                    Vector3 pPlus2 = GetAxisPosition(positions, resolution, x, z, alongX, 2);
                    Vector3 pPlus3 = GetAxisPosition(positions, resolution, x, z, alongX, 3);
                    return (-3f * pMinus1 - 10f * center + 18f * pPlus1 -
                            6f * pPlus2 + pPlus3) / 12f;
                }
            }
            else if (coordinate == limit - 1 && limit >= 4)
            {
                if (IsAxisSampleFinite(sourceHeights, resolution, x, z, alongX, 1) &&
                    IsAxisSampleFinite(sourceHeights, resolution, x, z, alongX, -1) &&
                    IsAxisSampleFinite(sourceHeights, resolution, x, z, alongX, -2) &&
                    IsAxisSampleFinite(sourceHeights, resolution, x, z, alongX, -3))
                {
                    Vector3 pMinus1 = GetAxisPosition(positions, resolution, x, z, alongX, -1);
                    Vector3 pMinus2 = GetAxisPosition(positions, resolution, x, z, alongX, -2);
                    Vector3 pMinus3 = GetAxisPosition(positions, resolution, x, z, alongX, -3);
                    Vector3 pPlus1 = GetAxisPosition(positions, resolution, x, z, alongX, 1);
                    return (3f * pPlus1 + 10f * center - 18f * pMinus1 +
                            6f * pMinus2 - pMinus3) / 12f;
                }
            }
            else if (coordinate == limit && limit >= 4)
            {
                if (IsAxisSampleFinite(sourceHeights, resolution, x, z, alongX, -1) &&
                    IsAxisSampleFinite(sourceHeights, resolution, x, z, alongX, -2) &&
                    IsAxisSampleFinite(sourceHeights, resolution, x, z, alongX, -3) &&
                    IsAxisSampleFinite(sourceHeights, resolution, x, z, alongX, -4))
                {
                    Vector3 pMinus1 = GetAxisPosition(positions, resolution, x, z, alongX, -1);
                    Vector3 pMinus2 = GetAxisPosition(positions, resolution, x, z, alongX, -2);
                    Vector3 pMinus3 = GetAxisPosition(positions, resolution, x, z, alongX, -3);
                    Vector3 pMinus4 = GetAxisPosition(positions, resolution, x, z, alongX, -4);
                    return (25f * center - 48f * pMinus1 + 36f * pMinus2 -
                            16f * pMinus3 + 3f * pMinus4) / 12f;
                }
            }

            bool hasPrevious = previous >= 0 &&
                IsFinite(sourceHeights[RasterIndex(
                    alongX ? previous : x,
                    alongX ? z : previous,
                    resolution)]);
            bool hasNext = next <= limit &&
                IsFinite(sourceHeights[RasterIndex(
                    alongX ? next : x,
                    alongX ? z : next,
                    resolution)]);

            if (hasPrevious && hasNext)
            {
                int previousIndex = alongX
                    ? centerIndex - 1
                    : centerIndex - resolution;
                int nextIndex = alongX
                    ? centerIndex + 1
                    : centerIndex + resolution;
                return (positions[nextIndex] - positions[previousIndex]) * 0.5f;
            }

            if (!hasPrevious && hasNext && next + 1 <= limit)
            {
                int secondIndex = alongX
                    ? centerIndex + 2
                    : centerIndex + (2 * resolution);
                int secondX = alongX ? next + 1 : x;
                int secondZ = alongX ? z : next + 1;
                if (IsFinite(sourceHeights[RasterIndex(secondX, secondZ, resolution)]))
                {
                    int nextIndex = alongX
                        ? centerIndex + 1
                        : centerIndex + resolution;
                    return (-3f * center + 4f * positions[nextIndex] -
                            positions[secondIndex]) * 0.5f;
                }
            }

            if (hasPrevious && !hasNext && previous - 1 >= 0)
            {
                int secondIndex = alongX
                    ? centerIndex - 2
                    : centerIndex - (2 * resolution);
                int secondX = alongX ? previous - 1 : x;
                int secondZ = alongX ? z : previous - 1;
                if (IsFinite(sourceHeights[RasterIndex(secondX, secondZ, resolution)]))
                {
                    int previousIndex = alongX
                        ? centerIndex - 1
                        : centerIndex - resolution;
                    return (3f * center - 4f * positions[previousIndex] +
                            positions[secondIndex]) * 0.5f;
                }
            }

            if (hasNext)
            {
                int nextIndex = alongX
                    ? centerIndex + 1
                    : centerIndex + resolution;
                return positions[nextIndex] - center;
            }

            if (hasPrevious)
            {
                int previousIndex = alongX
                    ? centerIndex - 1
                    : centerIndex - resolution;
                return center - positions[previousIndex];
            }

            return alongX ? Vector3.right : Vector3.forward;
        }

        private static bool IsAxisSampleFinite(
            NativeArray<float> sourceHeights,
            int resolution,
            int x,
            int z,
            bool alongX,
            int offset)
        {
            int sampleX = alongX ? x + offset : x;
            int sampleZ = alongX ? z : z + offset;
            if (sampleX < 0 || sampleX >= resolution ||
                sampleZ < 0 || sampleZ >= resolution)
                return false;
            return IsFinite(sourceHeights[RasterIndex(sampleX, sampleZ, resolution)]);
        }

        private static Vector3 GetAxisPosition(
            Vector3[] positions,
            int resolution,
            int x,
            int z,
            bool alongX,
            int offset)
        {
            int sampleX = alongX ? x + offset : x;
            int sampleZ = alongX ? z : z + offset;
            return positions[(sampleZ * resolution) + sampleX];
        }

        private static int RasterIndex(int x, int z, int resolution) =>
            ((resolution - 1 - z) * resolution) + x;

        private static bool IsFinite(float value)
        {
            return !float.IsNaN(value) && !float.IsInfinity(value);
        }
    }

    [BurstCompile(FloatPrecision.Standard, FloatMode.Fast)]
    internal struct BuildHeightVerticesJob : IJobParallelFor
    {
        [ReadOnly] public NativeArray<float> HeightSamples;
        [WriteOnly] public NativeArray<float3> Positions;
        [WriteOnly] public NativeArray<float2> TextureCoordinates;

        public int Resolution;
        public float TileSizeMetres;
        public float VerticalScale;
        public float3 LocalOrigin;

        public void Execute(int index)
        {
            int x = index % Resolution;
            int z = index / Resolution;
            int rasterIndex = ((Resolution - 1 - z) * Resolution) + x;
            float denominator = Resolution - 1f;
            float spacing = TileSizeMetres / denominator;

            float elevation = HeightSamples[rasterIndex];
            if (!math.isfinite(elevation))
                elevation = 0f;

            Positions[index] = LocalOrigin + new float3(
                x * spacing,
                elevation * VerticalScale,
                z * spacing);

            TextureCoordinates[index] = new float2(
                x / denominator,
                z / denominator);
        }
    }

    /// <summary>
    /// Parallel terrain vertex generation. The returned request owns native memory
    /// until Complete or Dispose is called.
    /// </summary>
    public static class BurstHeightTileMeshBuilder
    {
        public static HeightTileMeshBuildRequest Schedule(
            RuntimeHeightTileData data,
            float tileSizeMetres,
            float verticalScale,
            Vector3 localOrigin,
            int batchSize = 128)
        {
            if (data == null || data.Samples == null ||
                data.Width < 2 || data.Height < 2 ||
                data.Width != data.Height ||
                data.Samples.Length != data.Width * data.Height)
            {
                throw new ArgumentException("Runtime height tile data is invalid.", nameof(data));
            }

            return Schedule(
                data.Width,
                data.Samples,
                tileSizeMetres,
                verticalScale,
                localOrigin,
                batchSize);
        }

        public static HeightTileMeshBuildRequest Schedule(
            int resolution,
            float[] samples,
            float tileSizeMetres,
            float verticalScale,
            Vector3 localOrigin,
            int batchSize = 128)
        {
            if (resolution < 2)
                throw new ArgumentOutOfRangeException(nameof(resolution));
            if (samples == null || samples.Length != resolution * resolution)
                throw new ArgumentException("Sample count must equal resolution squared.", nameof(samples));
            if (!IsFinitePositive(tileSizeMetres))
                throw new ArgumentOutOfRangeException(nameof(tileSizeMetres));
            if (!IsFinite(verticalScale))
                throw new ArgumentOutOfRangeException(nameof(verticalScale));
            if (batchSize < 1)
                throw new ArgumentOutOfRangeException(nameof(batchSize));

            NativeArray<float> heights = default;
            NativeArray<float3> positions = default;
            NativeArray<float2> uvs = default;

            try
            {
                heights = new NativeArray<float>(samples, Allocator.Persistent);
                positions = new NativeArray<float3>(samples.Length, Allocator.Persistent);
                uvs = new NativeArray<float2>(samples.Length, Allocator.Persistent);

                var job = new BuildHeightVerticesJob
                {
                    HeightSamples = heights,
                    Positions = positions,
                    TextureCoordinates = uvs,
                    Resolution = resolution,
                    TileSizeMetres = tileSizeMetres,
                    VerticalScale = verticalScale,
                    LocalOrigin = new float3(localOrigin.x, localOrigin.y, localOrigin.z)
                };

                JobHandle handle = job.Schedule(samples.Length, batchSize);

                return new HeightTileMeshBuildRequest(
                    heights,
                    positions,
                    uvs,
                    handle,
                    resolution,
                    "REGNARIS Burst Height Tile");
            }
            catch
            {
                if (heights.IsCreated) heights.Dispose();
                if (positions.IsCreated) positions.Dispose();
                if (uvs.IsCreated) uvs.Dispose();
                throw;
            }
        }

        private static bool IsFinitePositive(float value) =>
            IsFinite(value) && value > 0f;

        private static bool IsFinite(float value) =>
            !float.IsNaN(value) && !float.IsInfinity(value);
    }
}
