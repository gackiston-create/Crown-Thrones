using System;

namespace Regnaris.Geography
{
    public static class WebMercatorProjection
    {
        public const double EarthRadiusMetres = 6378137d;
        public const double MaximumLatitude = 85.0511287798066d;
        public const double WorldHalfWidthMetres = Math.PI * EarthRadiusMetres;

        public static ProjectedCoordinate Project(GeoCoordinate coordinate)
        {
            double latitude = Clamp(coordinate.Latitude, -MaximumLatitude, MaximumLatitude);
            double latitudeRadians = DegreesToRadians(latitude);
            double longitudeRadians = DegreesToRadians(coordinate.Longitude);
            double easting = EarthRadiusMetres * longitudeRadians;
            double northing = EarthRadiusMetres *
                Math.Log(Math.Tan((Math.PI * 0.25d) + (latitudeRadians * 0.5d)));
            return new ProjectedCoordinate(easting, northing);
        }

        public static GeoCoordinate Unproject(ProjectedCoordinate coordinate)
        {
            double longitude = RadiansToDegrees(coordinate.Easting / EarthRadiusMetres);
            double latitude = RadiansToDegrees(
                (2d * Math.Atan(Math.Exp(coordinate.Northing / EarthRadiusMetres))) -
                (Math.PI * 0.5d));
            latitude = Clamp(latitude, -MaximumLatitude, MaximumLatitude);
            return new GeoCoordinate(latitude, longitude);
        }

        public static ProjectedBounds GetTileBounds(int zoom, int x, int y)
        {
            if (zoom < 0 || zoom > 30)
                throw new ArgumentOutOfRangeException(nameof(zoom));

            int count = 1 << zoom;
            if (x < 0 || x >= count)
                throw new ArgumentOutOfRangeException(nameof(x));
            if (y < 0 || y >= count)
                throw new ArgumentOutOfRangeException(nameof(y));

            double tileSpan = (2d * WorldHalfWidthMetres) / count;
            double west = -WorldHalfWidthMetres + (x * tileSpan);
            double east = west + tileSpan;
            double north = WorldHalfWidthMetres - (y * tileSpan);
            double south = north - tileSpan;
            return new ProjectedBounds(west, south, east, north);
        }

        private static double DegreesToRadians(double degrees) => degrees * (Math.PI / 180d);
        private static double RadiansToDegrees(double radians) => radians * (180d / Math.PI);
        private static double Clamp(double value, double minimum, double maximum) =>
            Math.Max(minimum, Math.Min(maximum, value));
    }
}
