using System;
using Regnaris.Geography;
using Regnaris.Streaming;
using UnityEngine;

namespace Regnaris.Terrain
{
    /// <summary>
    /// Converts a decoded XYZ elevation tile into a Burst mesh request.
    /// The mesh is local to the tile. The tile GameObject carries its local world position.
    /// Raster row zero is north; mesh local +Z is north.
    /// </summary>
    public static class TerrainTileMeshFactory
    {
        public static Vector3 GetLocalSouthWest(TileKey tileKey, LocalWorldFrame worldFrame)
        {
            if (worldFrame == null)
                throw new ArgumentNullException(nameof(worldFrame));

            ProjectedBounds bounds = tileKey.GetProjectedBounds();
            return worldFrame.ToUnity(
                new ProjectedCoordinate(bounds.West, bounds.South));
        }

        public static HeightTileMeshBuildRequest Schedule(
            RuntimeHeightTileData data,
            TileKey tileKey,
            LocalWorldFrame worldFrame,
            float verticalScale = 1f,
            int batchSize = 128,
            int meshResolution = 0)
        {
            if (data == null)
                throw new ArgumentNullException(nameof(data));
            if (worldFrame == null)
                throw new ArgumentNullException(nameof(worldFrame));
            if (data.Width != data.Height)
                throw new ArgumentException("Terrain height tiles must be square.", nameof(data));

            ProjectedBounds bounds = tileKey.GetProjectedBounds();

            // The Blender center-tile exporter scales elevation by the local
            // Web Mercator map scale at every raster row. Apply the identical
            // per-row correction to runtime/Burst neighbour tiles; otherwise
            // the center FBX and adjacent tiles have different vertical scales
            // and produce visible cliffs/seams at every tile boundary.
            float[] mercatorCorrectedSamples = new float[data.Samples.Length];
            int lastRow = data.Height - 1;
            for (int row = 0; row < data.Height; row++)
            {
                double northing = bounds.North -
                    ((double)row / lastRow) * bounds.Height;
                double mercatorRadians = northing / WebMercatorProjection.EarthRadiusMetres;
                float mercatorScale = (float)Math.Cosh(mercatorRadians);
                int rowOffset = row * data.Width;
                for (int column = 0; column < data.Width; column++)
                {
                    float elevation = data.Samples[rowOffset + column];
                    mercatorCorrectedSamples[rowOffset + column] =
                        float.IsNaN(elevation) || float.IsInfinity(elevation)
                            ? elevation
                            : elevation * mercatorScale;
                }
            }

            // Sharpen only existing high-relief peaks and valleys. Low-relief hills
            // stay rounded, and the edge fade preserves exact shared tile heights.
            mercatorCorrectedSamples = EnhanceMountainRelief(
                mercatorCorrectedSamples, data.Width, data.Height);

            int outputResolution = meshResolution <= 0 ? data.Width : meshResolution;
            if (outputResolution < 2 || outputResolution > data.Width)
                throw new ArgumentOutOfRangeException(nameof(meshResolution),
                    "Mesh resolution must be between 2 and the source tile resolution.");

            float[] meshSamples = outputResolution == data.Width
                ? mercatorCorrectedSamples
                : ResampleGrid(mercatorCorrectedSamples, data.Width, outputResolution);

            return BurstHeightTileMeshBuilder.Schedule(
                outputResolution,
                meshSamples,
                (float)bounds.Width,
                verticalScale,
                Vector3.zero,
                batchSize);
        }

        /// <summary>
        /// Deterministically samples a full-resolution RGHT grid onto a lower
        /// vertex grid. Endpoints are preserved exactly so neighbouring tiles
        /// share identical boundary coordinates and heights.
        /// </summary>
        public static float[] ResampleGrid(float[] source, int sourceResolution, int outputResolution)
        {
            if (source == null || sourceResolution < 2 || outputResolution < 2 ||
                outputResolution > sourceResolution ||
                source.Length != sourceResolution * sourceResolution)
                throw new ArgumentException("Invalid source or output grid dimensions.");

            if (sourceResolution == outputResolution)
                return (float[])source.Clone();

            var output = new float[outputResolution * outputResolution];
            double scale = (double)(sourceResolution - 1) / (outputResolution - 1);
            for (int y = 0; y < outputResolution; y++)
            {
                double sourceY = y * scale;
                int y0 = (int)Math.Floor(sourceY);
                int y1 = Math.Min(y0 + 1, sourceResolution - 1);
                float fy = (float)(sourceY - y0);
                for (int x = 0; x < outputResolution; x++)
                {
                    double sourceX = x * scale;
                    int x0 = (int)Math.Floor(sourceX);
                    int x1 = Math.Min(x0 + 1, sourceResolution - 1);
                    float fx = (float)(sourceX - x0);
                    float a = source[y0 * sourceResolution + x0];
                    float b = source[y0 * sourceResolution + x1];
                    float c = source[y1 * sourceResolution + x0];
                    float d = source[y1 * sourceResolution + x1];
                    int target = y * outputResolution + x;
                    if (!Finite(a) || !Finite(b) || !Finite(c) || !Finite(d))
                    {
                        output[target] = float.NaN;
                        continue;
                    }
                    float top = Mathf.Lerp(a, b, fx);
                    float bottom = Mathf.Lerp(c, d, fx);
                    output[target] = Mathf.Lerp(top, bottom, fy);
                }
            }
            return output;
        }

        public static float[] EnhanceMountainRelief(float[] samples, int width, int height)
        {
            if (samples == null || width < 2 || height < 2 || samples.Length != width * height)
                throw new ArgumentException("Height samples do not match the supplied dimensions.", nameof(samples));

            float[] enhanced = (float[])samples.Clone();
            if (width < 3 || height < 3) return enhanced;

            for (int row = 1; row < height - 1; row++)
            {
                int north = (row - 1) * width, middle = row * width, south = (row + 1) * width;
                for (int column = 1; column < width - 1; column++)
                {
                    int index = middle + column;
                    float c = samples[index];
                    float nw = samples[north + column - 1], n = samples[north + column], ne = samples[north + column + 1];
                    float w = samples[middle + column - 1], e = samples[middle + column + 1];
                    float sw = samples[south + column - 1], s = samples[south + column], se = samples[south + column + 1];
                    if (!Finite(c) || !Finite(nw) || !Finite(n) || !Finite(ne) ||
                        !Finite(w) || !Finite(e) || !Finite(sw) || !Finite(s) || !Finite(se))
                        continue;

                    float min = Mathf.Min(c, Mathf.Min(nw, Mathf.Min(n, Mathf.Min(ne, Mathf.Min(w,
                        Mathf.Min(e, Mathf.Min(sw, Mathf.Min(s, se))))))));
                    float max = Mathf.Max(c, Mathf.Max(nw, Mathf.Max(n, Mathf.Max(ne, Mathf.Max(w,
                        Mathf.Max(e, Mathf.Max(sw, Mathf.Max(s, se))))))));
                    bool isSummit = c >= max - 8f;
                    bool isBasin = c <= min + 8f;
                    if (!isSummit && !isBasin)
                        continue;

                    float mean = (4f * c + 2f * (n + s + e + w) + nw + ne + sw + se) / 16f;
                    float steepest = Mathf.Max(Mathf.Abs(c - n), Mathf.Abs(c - s),
                        Mathf.Abs(c - e), Mathf.Abs(c - w));
                    float residual = c - mean;
                    float rugged = Smooth(220f, 520f, max - min) * Smooth(40f, 150f, steepest);
                    float prominence = Smooth(20f, 80f, Mathf.Abs(residual));
                    float edge = Mathf.Clamp01(Mathf.Min(
                        Mathf.Min(row * 0.5f, (height - 1 - row) * 0.5f),
                        Mathf.Min(column * 0.5f, (width - 1 - column) * 0.5f)));
                    enhanced[index] = c + Mathf.Clamp(residual * 0.32f * rugged * prominence,
                        -70f, 70f) * edge;
                }
            }
            return enhanced;
        }

        private static float Smooth(float a, float b, float x)
        {
            float t = Mathf.Clamp01((x - a) / (b - a));
            return t * t * (3f - 2f * t);
        }

        private static bool Finite(float value) =>
            !float.IsNaN(value) && !float.IsInfinity(value);

        public static Mesh Build(
            RuntimeHeightTileData data,
            TileKey tileKey,
            LocalWorldFrame worldFrame,
            float verticalScale = 1f)
        {
            using (HeightTileMeshBuildRequest request =
                   Schedule(data, tileKey, worldFrame, verticalScale))
            {
                return request.Complete();
            }
        }
    }
}
