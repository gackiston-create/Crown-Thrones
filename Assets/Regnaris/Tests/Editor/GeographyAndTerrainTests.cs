using System;
using System.IO;
using System.IO.Compression;
using System.Text;
using NUnit.Framework;
using Regnaris.CameraSystem;
using Regnaris.Geography;
using Regnaris.Streaming;
using Regnaris.Terrain;
using UnityEngine;

namespace Regnaris.Tests
{
    public sealed class GeographyAndTerrainTests
    {
        [Test]
        public void Projection_RoundTripsRepresentativeCoordinates()
        {
            var source = new GeoCoordinate(51.5074d, -0.1278d);
            GeoCoordinate result = WebMercatorProjection.Unproject(
                WebMercatorProjection.Project(source));

            Assert.That(result.Latitude, Is.EqualTo(source.Latitude).Within(1e-8d));
            Assert.That(result.Longitude, Is.EqualTo(source.Longitude).Within(1e-8d));
        }

        [Test]
        public void Projection_ClampsLatitudeToMercatorLimit()
        {
            ProjectedCoordinate projected =
                WebMercatorProjection.Project(new GeoCoordinate(90d, 0d));
            GeoCoordinate result = WebMercatorProjection.Unproject(projected);

            Assert.That(
                result.Latitude,
                Is.EqualTo(WebMercatorProjection.MaximumLatitude).Within(1e-8d));
        }


        [Test]
        public void LocalWorldFrame_UsesNearestWrappedWorldCopy()
        {
            double halfWorld = WebMercatorProjection.WorldHalfWidthMetres;
            var frame = new LocalWorldFrame(new ProjectedCoordinate(halfWorld - 1000d, 0d));
            Vector3 local = frame.ToUnity(new ProjectedCoordinate(-halfWorld + 1000d, 0d));

            Assert.That(local.x, Is.EqualTo(2000f).Within(0.1f));
        }

        [Test]
        public void TileKey_EquatorAndPrimeMeridianUseExpectedXyz()
        {
            TileKey key = TileKey.FromCoordinate(new GeoCoordinate(0d, 0d), 2);

            Assert.AreEqual(2, key.X);
            Assert.AreEqual(2, key.Y);
            Assert.AreEqual(2, key.Zoom);
        }

        [Test]
        public void TileBounds_AdjacentTilesShareExactProjectedEdge()
        {
            ProjectedBounds west = WebMercatorProjection.GetTileBounds(4, 5, 7);
            ProjectedBounds east = WebMercatorProjection.GetTileBounds(4, 6, 7);

            Assert.AreEqual(west.East, east.West);
            Assert.AreEqual(west.North, east.North);
            Assert.AreEqual(west.South, east.South);
        }


        [Test]
        public void HybridCamera_MapsZoomProgressToAvailableTileLevels()
        {
            var cameraObject = new GameObject("Hybrid Camera Test");
            Camera nativeCamera = cameraObject.AddComponent<Camera>();
            HybridProjectionCamera hybrid = cameraObject.AddComponent<HybridProjectionCamera>();

            try
            {
                hybrid.Configure(Vector3.zero, 0f, 22000000f, 1000f);
                hybrid.ConfigureTileZoomRange(11);
                hybrid.SetZoomForTileLevel(7);

                Assert.AreEqual(7, hybrid.EstimatedTileZoom);
                Assert.That(
                    hybrid.CurrentHalfHeight,
                    Is.EqualTo(22000000f / Mathf.Pow(2f, 7f)).Within(2f));
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(cameraObject);
            }
        }

        [Test]
        public void HybridCamera_SupportsOnlyZoomZeroTerrain()
        {
            var cameraObject = new GameObject("Global Zoom Zero Test");
            cameraObject.AddComponent<Camera>();
            HybridProjectionCamera hybrid = cameraObject.AddComponent<HybridProjectionCamera>();

            try
            {
                hybrid.Configure(Vector3.zero, 0f, 22000000f, 1000f);
                hybrid.ConfigureTileZoomRange(0);
                hybrid.SetZoomForTileLevel(0);

                Assert.AreEqual(0, hybrid.MaximumTileZoom);
                Assert.AreEqual(0, hybrid.EstimatedTileZoom);
                Assert.AreEqual(0f, hybrid.Zoom01, 1e-5f);
                Assert.AreEqual(22000000f, hybrid.CurrentHalfHeight, 2f);
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(cameraObject);
            }
        }

        [Test]
        public void HybridCamera_EndsAtTruePerspectiveProjection()
        {
            var cameraObject = new GameObject("Hybrid Perspective Test");
            Camera nativeCamera = cameraObject.AddComponent<Camera>();
            HybridProjectionCamera hybrid = cameraObject.AddComponent<HybridProjectionCamera>();

            try
            {
                hybrid.Configure(Vector3.zero, 0f, 22000000f, 250f);
                Assert.AreEqual(0f, hybrid.ProjectionBlend, 1e-5f);

                hybrid.SetZoom(1f);

                Assert.AreEqual(1f, hybrid.ProjectionBlend, 1e-5f);
                Assert.IsFalse(nativeCamera.orthographic);
                Assert.AreEqual(0f, nativeCamera.projectionMatrix.m33, 1e-5f);
                Assert.That(nativeCamera.fieldOfView, Is.GreaterThan(0f));
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(cameraObject);
            }
        }

        [Test]
        public void TileMesh_RasterNorthRowMapsToPositiveUnityZ()
        {
            float[] northToSouthSamples = { 10f, 20f, 30f, 40f };
            Mesh mesh = HeightTileMeshBuilder.Build(
                2,
                northToSouthSamples,
                100f,
                1f,
                Vector3.zero);

            try
            {
                Vector3[] vertices = mesh.vertices;

                Assert.AreEqual(30f, vertices[0].y, 1e-5f);
                Assert.AreEqual(10f, vertices[2].y, 1e-5f);
                Assert.AreEqual(0f, vertices[0].z, 1e-5f);
                Assert.AreEqual(100f, vertices[2].z, 1e-5f);
                Assert.Greater(mesh.normals[0].y, 0f);
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(mesh);
            }
        }

        [Test]
        public void TileMesh_NodataSamplesDoNotCreateNanVertices()
        {
            float[] samples = { float.NaN, 1f, 2f, float.NaN };
            Mesh mesh = HeightTileMeshBuilder.Build(
                2,
                samples,
                50f,
                1f,
                Vector3.zero);

            try
            {
                foreach (Vector3 vertex in mesh.vertices)
                {
                    Assert.IsFalse(float.IsNaN(vertex.y));
                    Assert.IsFalse(float.IsInfinity(vertex.y));
                }
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(mesh);
            }
        }


        [Test]
        public void TileMesh_NodataCellsAreLeftForWaterLayer()
        {
            float[] samples = { 10f, float.NaN, 30f, 40f };
            Mesh mesh = HeightTileMeshBuilder.Build(
                2,
                samples,
                100f,
                1f,
                Vector3.zero);

            try
            {
                Assert.AreEqual(0, mesh.triangles.Length);
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(mesh);
            }
        }

        [Test]
        public void RghtReader_DecodesHeaderAndPreservesNodata()
        {
            byte[] bytes = BuildRghtTile(2, 2, new[] { 10f, float.NaN, 30f, 40f });
            bool success = HeightTileFileReader.TryDecode(
                bytes,
                out RuntimeHeightTileData data,
                out string error);

            Assert.IsTrue(success, error);
            Assert.AreEqual(2, data.Width);
            Assert.AreEqual(2, data.Height);
            Assert.IsTrue(data.HasNoData);
            Assert.AreEqual(10f, data.MinimumElevation, 1e-5f);
            Assert.AreEqual(40f, data.MaximumElevation, 1e-5f);
            Assert.IsTrue(float.IsNaN(data.Samples[1]));
        }

        [Test]
        public void RghtReader_RejectsDamagedPayloadChecksum()
        {
            byte[] bytes = BuildRghtTile(2, 2, new[] { 10f, 20f, 30f, 40f });
            bytes[HeightTileFileReader.HeaderSize] ^= 0x40;

            bool success = HeightTileFileReader.TryDecode(
                bytes,
                out RuntimeHeightTileData data,
                out string error);

            Assert.IsFalse(success);
            Assert.IsNull(data);
            StringAssert.Contains("CRC32", error);
        }

        [Test]
        public void RghtReader_AcceptsNative1025Resolution()
        {
            const int resolution = 1025;
            Assert.AreEqual(resolution, HeightTileFileReader.MaximumRuntimeResolution);
            var samples = new float[resolution * resolution];
            samples[samples.Length - 1] = 1250f;
            byte[] bytes = BuildRghtTile(resolution, resolution, samples);

            bool success = HeightTileFileReader.TryDecode(
                bytes,
                out RuntimeHeightTileData data,
                out string error);

            Assert.IsTrue(success, error);
            Assert.AreEqual(resolution, data.Width);
            Assert.AreEqual(resolution, data.Height);
            Assert.AreEqual(1250f, data.MaximumElevation, 1e-4f);
        }

        [Test]
        public void BurstBuilder_UsesSameNorthSouthSampleOrientation()
        {
            byte[] bytes = BuildRghtTile(2, 2, new[] { 10f, 20f, 30f, 40f });
            Assert.IsTrue(HeightTileFileReader.TryDecode(
                bytes,
                out RuntimeHeightTileData data,
                out string error), error);

            using (HeightTileMeshBuildRequest request =
                   BurstHeightTileMeshBuilder.Schedule(
                       data,
                       100f,
                       2f,
                       Vector3.zero,
                       1))
            {
                Mesh mesh = request.Complete();
                try
                {
                    Vector3[] vertices = mesh.vertices;
                    Assert.AreEqual(60f, vertices[0].y, 1e-4f);
                    Assert.AreEqual(20f, vertices[2].y, 1e-4f);
                }
                finally
                {
                    UnityEngine.Object.DestroyImmediate(mesh);
                }
            }
        }

        [Test]
        public void TerrainMeshResampler_PreservesGridCornersAndAllFourEdges()
        {
            const int sourceResolution = 5;
            var source = new float[sourceResolution * sourceResolution];
            for (int y = 0; y < sourceResolution; y++)
            for (int x = 0; x < sourceResolution; x++)
                source[y * sourceResolution + x] = y * 100f + x * 10f;

            float[] sampled = TerrainTileMeshFactory.ResampleGrid(source, 5, 3);
            Assert.AreEqual(9, sampled.Length);
            Assert.AreEqual(source[0], sampled[0], 1e-5f);
            Assert.AreEqual(source[4], sampled[2], 1e-5f);
            Assert.AreEqual(source[20], sampled[6], 1e-5f);
            Assert.AreEqual(source[24], sampled[8], 1e-5f);
            Assert.AreEqual(source[2], sampled[1], 1e-5f);
            Assert.AreEqual(source[22], sampled[7], 1e-5f);
            Assert.AreEqual(source[10], sampled[3], 1e-5f);
            Assert.AreEqual(source[14], sampled[5], 1e-5f);
        }

        [Test]
        public void TerrainMeshResampler_UsesDeterministicBilinearSampling()
        {
            var source = new float[16];
            for (int y = 0; y < 4; y++)
            for (int x = 0; x < 4; x++)
                source[y * 4 + x] = x + y * 10f;

            float[] first = TerrainTileMeshFactory.ResampleGrid(source, 4, 3);
            float[] second = TerrainTileMeshFactory.ResampleGrid(source, 4, 3);
            CollectionAssert.AreEqual(first, second);
            Assert.AreEqual(16.5f, first[4], 1e-5f);
        }

        [Test]
        public void TerrainMeshResampler_PropagatesNoDataInsteadOfInventingHeights()
        {
            var source = new float[16];
            for (int i = 0; i < source.Length; i++)
                source[i] = i;
            source[1 * 4 + 1] = float.NaN;

            float[] sampled = TerrainTileMeshFactory.ResampleGrid(source, 4, 3);
            Assert.IsTrue(float.IsNaN(sampled[4]));
            Assert.IsFalse(float.IsNaN(sampled[0]));
            Assert.IsFalse(float.IsNaN(sampled[8]));
        }

        [Test]
        public void TerrainMeshResampler_RejectsUpsamplingAndInvalidDimensions()
        {
            Assert.Throws<ArgumentException>(() =>
                TerrainTileMeshFactory.ResampleGrid(new float[9], 3, 4));
            Assert.Throws<ArgumentException>(() =>
                TerrainTileMeshFactory.ResampleGrid(new float[8], 3, 2));
        }

        [Test]
        public void TerrainReliefEnhancer_LeavesGentleRollingHillsRounded()
        {
            const int resolution = 9;
            var hill = new float[resolution * resolution];
            for (int z = 0; z < resolution; z++)
            for (int x = 0; x < resolution; x++)
            {
                float dx = x - 4f, dz = z - 4f;
                hill[z * resolution + x] = 250f - 5f * (dx * dx + dz * dz);
            }
            float[] enhanced = TerrainTileMeshFactory.EnhanceMountainRelief(hill, resolution, resolution);
            for (int i = 0; i < hill.Length; i++)
                Assert.AreEqual(hill[i], enhanced[i], 1e-5f);
        }

        [Test]
        public void TerrainReliefEnhancer_SharpensExistingProminentMountainPeak()
        {
            const int resolution = 9;
            var mountain = new float[resolution * resolution];
            mountain[4 * resolution + 4] = 500f;
            mountain[0] = 500f;
            float[] enhanced = TerrainTileMeshFactory.EnhanceMountainRelief(mountain, resolution, resolution);
            Assert.Greater(enhanced[4 * resolution + 4], 500f);
            Assert.AreEqual(500f, enhanced[0], 1e-5f);
            Assert.AreEqual(0f, enhanced[8 * resolution + 8], 1e-5f);
        }

        [Test]
        public void TerrainReliefEnhancer_DoesNotSharpenAMonotonicSlopeWithoutASummit()
        {
            const int resolution = 9;
            var slope = new float[resolution * resolution];
            for (int z = 0; z < resolution; z++)
            for (int x = 0; x < resolution; x++)
                slope[z * resolution + x] = x * 110f + z * 35f;

            float[] enhanced = TerrainTileMeshFactory.EnhanceMountainRelief(slope, resolution, resolution);
            CollectionAssert.AreEqual(slope, enhanced);
        }

        [Test]
        public void NaturalVegetationMask_RecognizesForestButNotWetlandOrShrubland()
        {
            Assert.IsTrue(NaturalVegetationTileRenderer.IsForestMaskPixel(new Color32(43, 91, 48, 255)));
            Assert.IsTrue(NaturalVegetationTileRenderer.IsForestMaskPixel(new Color32(47, 105, 83, 255)));
            Assert.IsFalse(NaturalVegetationTileRenderer.IsForestMaskPixel(new Color32(83, 129, 111, 255)));
            Assert.IsFalse(NaturalVegetationTileRenderer.IsForestMaskPixel(new Color32(116, 128, 62, 255)));
        }

        [Test]
        public void NaturalVegetationRenderer_GeneratesClustersOnlyForForestPixels()
        {
            const int resolution = 17;
            var vertices = new Vector3[resolution * resolution];
            var normals = new Vector3[resolution * resolution];
            for (int z = 0; z < resolution; z++)
            for (int x = 0; x < resolution; x++)
            {
                int index = z * resolution + x;
                vertices[index] = new Vector3(x * 1000f, 0f, z * 1000f);
                normals[index] = Vector3.up;
            }

            var mesh = new Mesh();
            mesh.vertices = vertices;
            mesh.normals = normals;
            mesh.RecalculateBounds();

            var mask = new Texture2D(resolution, resolution, TextureFormat.RGBA32, false, false);
            var pixels = new Color32[resolution * resolution];
            for (int i = 0; i < pixels.Length; i++)
                pixels[i] = new Color32(43, 91, 48, 255);
            mask.SetPixels32(pixels);
            mask.Apply(false, false);

            var tile = new GameObject("Vegetation Runtime Contract Test");
            try
            {
                NaturalVegetationTileRenderer renderer = tile.AddComponent<NaturalVegetationTileRenderer>();
                renderer.Rebuild(mesh, mask);
                Assert.AreEqual((resolution - 2) * (resolution - 2), renderer.ForestClusterCount);

                for (int i = 0; i < pixels.Length; i++)
                    pixels[i] = new Color32(83, 129, 111, 255);
                mask.SetPixels32(pixels);
                mask.Apply(false, false);
                renderer.Rebuild(mesh, mask);
                Assert.AreEqual(0, renderer.TotalClusterCount);
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(tile);
                UnityEngine.Object.DestroyImmediate(mesh);
                UnityEngine.Object.DestroyImmediate(mask);
            }
        }

        [Test]
        public void TerrainReliefEnhancer_PreservesNoDataAndDoesNotEnhanceAcrossIt()
        {
            const int resolution = 9;
            var samples = new float[resolution * resolution];
            samples[4 * resolution + 4] = 500f;
            samples[3 * resolution + 3] = float.NaN;
            float[] enhanced = TerrainTileMeshFactory.EnhanceMountainRelief(samples, resolution, resolution);
            Assert.IsTrue(float.IsNaN(enhanced[3 * resolution + 3]));
            Assert.AreEqual(samples[4 * resolution + 4], enhanced[4 * resolution + 4], 1e-5f);
        }

        [Test]
        public void HybridCamera_KeepsUsableDepthRatioAtContinentalZoom()
        {
            var cameraObject = new GameObject("Depth Ratio Test Camera");
            try
            {
                Camera camera = cameraObject.AddComponent<Camera>();
                HybridProjectionCamera hybrid = cameraObject.AddComponent<HybridProjectionCamera>();
                hybrid.Configure(Vector3.zero, 1f, 22000000f, 626000f * 0.52f);
                Assert.Less(camera.farClipPlane / camera.nearClipPlane, 1000f);
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(cameraObject);
            }
        }

        private static byte[] BuildRghtTile(int width, int height, float[] samples)
        {
            Assert.AreEqual(width * height, samples.Length);

            float minimum = float.PositiveInfinity;
            float maximum = float.NegativeInfinity;
            for (int i = 0; i < samples.Length; i++)
            {
                if (float.IsNaN(samples[i]))
                    continue;

                minimum = Math.Min(minimum, samples[i]);
                maximum = Math.Max(maximum, samples[i]);
            }

            using (var payloadStream = new MemoryStream())
            using (var payloadWriter = new BinaryWriter(payloadStream))
            {
                for (int i = 0; i < samples.Length; i++)
                    WriteSingleLittleEndian(payloadWriter, samples[i]);

                byte[] payload = payloadStream.ToArray();
                uint crc = ComputeCrc32(payload);

                using (var stream = new MemoryStream())
                using (var writer = new BinaryWriter(stream))
                {
                    writer.Write(Encoding.ASCII.GetBytes("RGHT"));
                    WriteUInt16LittleEndian(writer, HeightTileFileReader.CurrentVersion);
                    WriteUInt16LittleEndian(writer, 1);
                    WriteUInt32LittleEndian(writer, (uint)width);
                    WriteUInt32LittleEndian(writer, (uint)height);
                    WriteSingleLittleEndian(writer, minimum);
                    WriteSingleLittleEndian(writer, maximum);
                    WriteSingleLittleEndian(writer, float.NaN);
                    WriteUInt32LittleEndian(writer, crc);
                    using (var compressed = new MemoryStream())
                    {
                        using (var deflater = new DeflateStream(
                                   compressed,
                                   CompressionMode.Compress,
                                   true))
                        {
                            deflater.Write(payload, 0, payload.Length);
                        }

                        writer.Write(compressed.ToArray());
                    }

                    return stream.ToArray();
                }
            }
        }

        private static void WriteUInt16LittleEndian(BinaryWriter writer, ushort value)
        {
            writer.Write((byte)(value & 0xFF));
            writer.Write((byte)((value >> 8) & 0xFF));
        }

        private static void WriteUInt32LittleEndian(BinaryWriter writer, uint value)
        {
            writer.Write((byte)(value & 0xFF));
            writer.Write((byte)((value >> 8) & 0xFF));
            writer.Write((byte)((value >> 16) & 0xFF));
            writer.Write((byte)((value >> 24) & 0xFF));
        }

        private static void WriteSingleLittleEndian(BinaryWriter writer, float value)
        {
            byte[] bytes = BitConverter.GetBytes(value);
            if (!BitConverter.IsLittleEndian)
                Array.Reverse(bytes);

            writer.Write(bytes);
        }

        private static uint ComputeCrc32(byte[] bytes)
        {
            uint crc = 0xFFFFFFFFu;

            for (int i = 0; i < bytes.Length; i++)
            {
                crc ^= bytes[i];
                for (int bit = 0; bit < 8; bit++)
                {
                    uint mask = (uint)-(int)(crc & 1u);
                    crc = (crc >> 1) ^ (0xEDB88320u & mask);
                }
            }

            return ~crc;
        }
    }
}
