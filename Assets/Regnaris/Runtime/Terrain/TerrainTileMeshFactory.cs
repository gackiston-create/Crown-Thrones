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
            return BurstHeightTileMeshBuilder.Schedule(
                data,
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
