using System;

namespace Regnaris.Geography
{
    /// <summary>
    /// Axis-aligned bounds in EPSG:3857 metres.
    /// Easting is Unity X. Northing is Unity Z.
    /// </summary>
    public readonly struct ProjectedBounds
    {
        public double West { get; }
        public double South { get; }
        public double East { get; }
        public double North { get; }
        public double Width => East - West;
        public double Height => North - South;

        public ProjectedBounds(double west, double south, double east, double north)
        {
            if (double.IsNaN(west) || double.IsInfinity(west) ||
                double.IsNaN(south) || double.IsInfinity(south) ||
                double.IsNaN(east) || double.IsInfinity(east) ||
                double.IsNaN(north) || double.IsInfinity(north))
                throw new ArgumentOutOfRangeException(nameof(west), "Projected bounds must be finite.");

            if (west >= east || south >= north)
                throw new ArgumentException("Projected bounds must have positive width and height.");

            West = west;
            South = south;
            East = east;
            North = north;
        }
    }
}
