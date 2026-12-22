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
        private Texture2D naturalMaskTexture;
        private Texture2D ownedLandWaterMask;
        private static readonly int LandWaterMaskId = Shader.PropertyToID("_LandWaterMask");
        private static readonly int LandWaterMaskEnabledId = Shader.PropertyToID("_LandWaterMaskEnabled");
        private NaturalVegetationTileRenderer vegetationRenderer;
        private MaterialPropertyBlock propertyBlock;
        private static readonly int NaturalMaskId = Shader.PropertyToID("_NaturalMask");
        private static readonly int NaturalMaskEnabledId = Shader.PropertyToID("_NaturalMaskEnabled");
        private static readonly int LandWaterMaskId = Shader.PropertyToID("_LandWaterMask");
        private static readonly int LandWaterMaskEnabledId = Shader.PropertyToID("_LandWaterMaskEnabled");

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
            RefreshVegetation();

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

            if (ownedNaturalMask != null && ownedNaturalMask != texture)
                DestroyObject(ownedNaturalMask);
            ownedNaturalMask = takeOwnership ? texture : null;
            naturalMaskTexture = texture;

            if (propertyBlock == null)
                propertyBlock = new MaterialPropertyBlock();

            meshRenderer.GetPropertyBlock(propertyBlock);
            propertyBlock.SetTexture(NaturalMaskId, texture);
            propertyBlock.SetFloat(NaturalMaskEnabledId, texture != null ? 1f : 0f);
            meshRenderer.SetPropertyBlock(propertyBlock);
            RefreshVegetation();
        }


        public void SetLandWaterMask(Texture2D texture, bool takeOwnership = false)
        {
            EnsureComponents();
            if (ownedLandWaterMask != null && ownedLandWaterMask != texture)
                DestroyObject(ownedLandWaterMask);
            ownedLandWaterMask = takeOwnership ? texture : null;

            if (propertyBlock == null)
                propertyBlock = new MaterialPropertyBlock();

            meshRenderer.GetPropertyBlock(propertyBlock);
            propertyBlock.SetTexture(LandWaterMaskId, texture);
            propertyBlock.SetFloat(LandWaterMaskEnabledId, texture != null ? 1f : 0f);
            meshRenderer.SetPropertyBlock(propertyBlock);

            // The bathymetric water mesh is a sibling renderer using the same
            // tile UVs. Apply the same polygon topology so below-sea-level land
            // is not rendered as ocean merely because its DEM height is negative.
            Transform waterTransform = transform.Find("Bathymetric Water");
            if (waterTransform != null)
            {
                MeshRenderer waterRenderer = waterTransform.GetComponent<MeshRenderer>();
                if (waterRenderer != null)
                {
                    var waterBlock = new MaterialPropertyBlock();
                    waterRenderer.GetPropertyBlock(waterBlock);
                    waterBlock.SetTexture(LandWaterMaskId, texture);
                    waterBlock.SetFloat(
                        LandWaterMaskEnabledId, texture != null ? 1f : 0f);
                    waterRenderer.SetPropertyBlock(waterBlock);
                }
            }
        }

        private void RefreshVegetation()
        {
            if (naturalMaskTexture == null || meshFilter.sharedMesh == null)
            {
                if (vegetationRenderer != null)
                    vegetationRenderer.Clear();
                return;
            }

            if (vegetationRenderer == null)
            {
                vegetationRenderer = GetComponent<NaturalVegetationTileRenderer>();
                if (vegetationRenderer == null)
                    vegetationRenderer = gameObject.AddComponent<NaturalVegetationTileRenderer>();
            }

            vegetationRenderer.Rebuild(meshFilter.sharedMesh, naturalMaskTexture);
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
            if (ownedLandWaterMask != null) DestroyObject(ownedLandWaterMask);
        }

        private static void DestroyObject(Object value)
        {
            if (Application.isPlaying) Destroy(value);
            else DestroyImmediate(value);
        }
    }
}
