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

                    if (!IsFinite(position.x) || !IsFinite(position.y) ||
                        !IsFinite(position.z) || !IsFinite(uv.x) || !IsFinite(uv.y))
                    {
                        throw new InvalidOperationException(
                            "Burst terrain generation produced a non-finite vertex or UV at index " + i +
                            ". Refusing to upload an invalid mesh.");
                    }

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
                mesh.RecalculateNormals();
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

        private static bool IsFinite(float value)
        {
            return !float.IsNaN(value) && !float.IsInfinity(value);
        }
    }

    // No-fast-math is intentional: FloatMode.Fast permits assumptions that
    // NaN/Infinity do not occur, which can optimize away the NoData guard below.
    [BurstCompile(FloatPrecision.Standard, FloatMode.Strict)]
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
            if (!IsFinite(localOrigin.x) || !IsFinite(localOrigin.y) ||
                !IsFinite(localOrigin.z))
                throw new ArgumentException("Local mesh origin must be finite.", nameof(localOrigin));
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
