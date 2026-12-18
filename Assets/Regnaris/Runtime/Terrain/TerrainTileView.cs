using UnityEngine;

namespace Regnaris.Terrain
{
    [DisallowMultipleComponent]
    [RequireComponent(typeof(MeshFilter), typeof(MeshRenderer))]
    public sealed class TerrainTileView : MonoBehaviour
    {
        private MeshFilter meshFilter;
        private MeshRenderer meshRenderer;
        private Mesh ownedMesh;
        private Material ownedMaterial;

        public Mesh SharedMesh
        {
            get
            {
                EnsureComponents();
                return meshFilter.sharedMesh;
            }
        }

        private void Awake()
        {
            EnsureComponents();
        }

        public void SetMesh(Mesh mesh, Material material = null, bool takeMaterialOwnership = false)
        {
            EnsureComponents();

            if (ownedMesh != null && ownedMesh != mesh)
                DestroyObject(ownedMesh);

            ownedMesh = mesh;
            meshFilter.sharedMesh = mesh;

            if (takeMaterialOwnership && material != null)
            {
                if (ownedMaterial != null && ownedMaterial != material)
                    DestroyObject(ownedMaterial);

                ownedMaterial = material;
            }

            if (material != null)
                meshRenderer.sharedMaterial = material;
        }

        private void EnsureComponents()
        {
            if (meshFilter == null) meshFilter = GetComponent<MeshFilter>();
            if (meshRenderer == null) meshRenderer = GetComponent<MeshRenderer>();
        }

        private void OnDestroy()
        {
            if (ownedMesh != null) DestroyObject(ownedMesh);
            if (ownedMaterial != null) DestroyObject(ownedMaterial);
        }

        private static void DestroyObject(Object value)
        {
            if (Application.isPlaying) Destroy(value);
            else DestroyImmediate(value);
        }
    }
}
