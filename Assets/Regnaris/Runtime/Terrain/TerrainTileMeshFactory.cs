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
            int batchSize = 128)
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

            return BurstHeightTileMeshBuilder.Schedule(
                data.Width,
                mercatorCorrectedSamples,
                (float)bounds.Width,
                verticalScale,
                Vector3.zero,
                batchSize);
        }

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
