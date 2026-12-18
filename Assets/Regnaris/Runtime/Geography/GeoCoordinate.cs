using System;

namespace Regnaris.Geography
{
    /// <summary>
    /// Geographic longitude/latitude in decimal degrees.
    /// Longitude is normalized to [-180, 180]. Latitude is validated.
    /// </summary>
    public readonly struct GeoCoordinate : IEquatable<GeoCoordinate>
    {
        public double Latitude { get; }
        public double Longitude { get; }

        public GeoCoordinate(double latitude, double longitude)
        {
            if (double.IsNaN(latitude) || double.IsInfinity(latitude) ||
                latitude < -90d || latitude > 90d)
                throw new ArgumentOutOfRangeException(nameof(latitude));

            if (double.IsNaN(longitude) || double.IsInfinity(longitude))
                throw new ArgumentOutOfRangeException(nameof(longitude));

            Latitude = latitude;
            Longitude = NormalizeLongitude(longitude);
        }

        public bool Equals(GeoCoordinate other) =>
            Latitude.Equals(other.Latitude) && Longitude.Equals(other.Longitude);

        public override bool Equals(object obj) =>
            obj is GeoCoordinate other && Equals(other);

        public override int GetHashCode()
        {
            unchecked { return (Latitude.GetHashCode() * 397) ^ Longitude.GetHashCode(); }
        }

        public override string ToString() =>
            string.Format(
                System.Globalization.CultureInfo.InvariantCulture,
                "{0:F6}, {1:F6}",
                Latitude,
                Longitude);

        public static bool operator ==(GeoCoordinate left, GeoCoordinate right) =>
            left.Equals(right);

        public static bool operator !=(GeoCoordinate left, GeoCoordinate right) =>
            !left.Equals(right);

        private static double NormalizeLongitude(double longitude)
        {
            double value = longitude % 360d;
            if (value > 180d) value -= 360d;
            else if (value < -180d) value += 360d;
            return value;
        }
    }

    /// <summary>
    /// Web Mercator coordinates in metres. Keep these values in double precision.
    /// Convert to local Unity coordinates only after subtracting a nearby world origin.
    /// </summary>
    public readonly struct ProjectedCoordinate
    {
        public double Easting { get; }
        public double Northing { get; }

        public ProjectedCoordinate(double easting, double northing)
        {
            if (double.IsNaN(easting) || double.IsInfinity(easting))
                throw new ArgumentOutOfRangeException(nameof(easting));
            if (double.IsNaN(northing) || double.IsInfinity(northing))
                throw new ArgumentOutOfRangeException(nameof(northing));

            Easting = easting;
            Northing = northing;
        }
    }
}
