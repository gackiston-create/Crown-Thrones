using UnityEngine;

namespace Regnaris.Terrain
{
    [CreateAssetMenu(fileName = "HeightTile", menuName = "REGNARIS/Terrain/Height Tile Data")]
    public sealed class HeightTileData : ScriptableObject
    {
        [SerializeField, Min(2)] private int resolution = 2;
        [SerializeField] private float[] samples = new float[4];
        [SerializeField] private float sourceHeightScale = 1f;

        public int Resolution => resolution;
        public float[] Samples => samples;
        public float SourceHeightScale => sourceHeightScale;

        public bool IsValid =>
            resolution >= 2 &&
            samples != null &&
            samples.Length == resolution * resolution;

        public bool TryGetSample(int x, int z, out float value)
        {
            if (!IsValid || x < 0 || x >= resolution || z < 0 || z >= resolution)
            {
                value = 0f;
                return false;
            }

            value = samples[(z * resolution) + x] * sourceHeightScale;
            return true;
        }

        private void OnValidate()
        {
            if (resolution < 2) resolution = 2;
            if (sourceHeightScale <= 0f) sourceHeightScale = 1f;
        }
    }
}
