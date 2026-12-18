using System;
using Regnaris.Geography;

namespace Regnaris.Streaming
{
    /// <summary>
    /// Stable Web Mercator XYZ tile identity. X is clamped at the world edge; Y never wraps.
    /// </summary>
    public readonly struct TileKey : IEquatable<TileKey>
    {
        public int Zoom { get; }
        public int X { get; }
        public int Y { get; }

        public TileKey(int zoom, int x, int y)
        {
            if (zoom < 0 || zoom > 30)
                throw new ArgumentOutOfRangeException(nameof(zoom));

            int count = 1 << zoom;
            if (x < 0 || x >= count)
                throw new ArgumentOutOfRangeException(nameof(x));
            if (y < 0 || y >= count)
                throw new ArgumentOutOfRangeException(nameof(y));

            Zoom = zoom;
            X = x;
            Y = y;
        }

        public static TileKey FromCoordinate(GeoCoordinate coordinate, int zoom)
        {
            if (zoom < 0 || zoom > 30)
                throw new ArgumentOutOfRangeException(nameof(zoom));

            int count = 1 << zoom;
            double latitude = Math.Max(
                -WebMercatorProjection.MaximumLatitude,
                Math.Min(WebMercatorProjection.MaximumLatitude, coordinate.Latitude));
            double xValue = ((coordinate.Longitude + 180d) / 360d) * count;
            double latitudeRadians = latitude * (Math.PI / 180d);
            double tangent = Math.Tan(latitudeRadians);
            double asinh = Math.Log(tangent + Math.Sqrt((tangent * tangent) + 1d));
            double yValue = (1d - (asinh / Math.PI)) * 0.5d * count;

            int x = Clamp((int)Math.Floor(xValue), 0, count - 1);
            int y = Clamp((int)Math.Floor(yValue), 0, count - 1);
            return new TileKey(zoom, x, y);
        }

        public ProjectedBounds GetProjectedBounds() =>
            WebMercatorProjection.GetTileBounds(Zoom, X, Y);

        public double GetTileSizeMetres() => GetProjectedBounds().Width;
        public string ToPath() => Zoom + "/" + X + "/" + Y;

        public bool Equals(TileKey other) =>
            Zoom == other.Zoom && X == other.X && Y == other.Y;

        public override bool Equals(object obj) =>
            obj is TileKey other && Equals(other);

        public override int GetHashCode()
        {
            unchecked
            {
                int hash = Zoom;
                hash = (hash * 397) ^ X;
                hash = (hash * 397) ^ Y;
                return hash;
            }
        }

        public override string ToString() => ToPath();
        public static bool operator ==(TileKey left, TileKey right) => left.Equals(right);
        public static bool operator !=(TileKey left, TileKey right) => !left.Equals(right);

        private static int Clamp(int value, int minimum, int maximum) =>
            Math.Max(minimum, Math.Min(maximum, value));
    }
}
