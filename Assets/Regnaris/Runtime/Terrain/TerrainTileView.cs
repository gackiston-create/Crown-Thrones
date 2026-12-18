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
        private Texture2D ownedNaturalMask;
        private MaterialPropertyBlock propertyBlock;
        private static readonly int NaturalMaskId = Shader.PropertyToID("_NaturalMask");
        private static readonly int NaturalMaskEnabledId = Shader.PropertyToID("_NaturalMaskEnabled");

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

        public void SetNaturalMask(Texture2D texture, bool takeOwnership = false)
        {
            EnsureComponents();
            if (takeOwnership && texture != null && ownedNaturalMask != texture)
            {
                if (ownedNaturalMask != null)
                    DestroyObject(ownedNaturalMask);
                ownedNaturalMask = texture;
            }

            if (propertyBlock == null)
                propertyBlock = new MaterialPropertyBlock();

            meshRenderer.GetPropertyBlock(propertyBlock);
            propertyBlock.SetTexture(NaturalMaskId, texture);
            propertyBlock.SetFloat(NaturalMaskEnabledId, texture != null ? 1f : 0f);
            meshRenderer.SetPropertyBlock(propertyBlock);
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
            if (ownedNaturalMask != null) DestroyObject(ownedNaturalMask);
        }

        private static void DestroyObject(Object value)
        {
            if (Application.isPlaying) Destroy(value);
            else DestroyImmediate(value);
        }
    }
}
