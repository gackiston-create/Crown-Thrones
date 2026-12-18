using UnityEngine;

namespace Regnaris.Geography
{
    /// <summary>
    /// Converts global projected metre coordinates into nearby Unity float coordinates.
    /// The origin must stay close to the active view to preserve float precision.
    /// </summary>
    public sealed class LocalWorldFrame
    {
        public ProjectedCoordinate Origin { get; private set; }

        public LocalWorldFrame(ProjectedCoordinate origin)
        {
            Origin = origin;
        }

        public Vector3 ToUnity(ProjectedCoordinate coordinate, float elevationMetres = 0f)
        {
            double eastingDelta = coordinate.Easting - Origin.Easting;
            double worldWidth = 2d * WebMercatorProjection.WorldHalfWidthMetres;

            // Keep wrapped tiles beside the active view at the antimeridian.
            if (eastingDelta > WebMercatorProjection.WorldHalfWidthMetres)
                eastingDelta -= worldWidth;
            else if (eastingDelta < -WebMercatorProjection.WorldHalfWidthMetres)
                eastingDelta += worldWidth;

            return new Vector3(
                (float)eastingDelta,
                elevationMetres,
                (float)(coordinate.Northing - Origin.Northing));
        }

        public ProjectedCoordinate ToProjected(Vector3 localPosition)
        {
            return new ProjectedCoordinate(
                Origin.Easting + localPosition.x,
                Origin.Northing + localPosition.z);
        }

        public void Rebase(ProjectedCoordinate newOrigin)
        {
            Origin = newOrigin;
        }
    }
}
