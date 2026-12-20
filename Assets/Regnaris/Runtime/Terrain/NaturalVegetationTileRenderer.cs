using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

namespace Regnaris.Terrain
{
    /// <summary>
    /// Draws compact low-poly forest clusters from the real natural-land-cover mask.
    /// Instances are batched per tile; no per-tree GameObjects are created.
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class NaturalVegetationTileRenderer : MonoBehaviour
    {
        private const int MaxInstancesPerBiome = 512;
        private const int MaxBatchSize = 1023;
        private const float MaximumPixelSpacing = 9000f;

        private readonly List<Matrix4x4> forestInstances = new List<Matrix4x4>();
        private readonly List<Matrix4x4> mangroveInstances = new List<Matrix4x4>();
        private readonly Matrix4x4[] batchMatrices = new Matrix4x4[MaxBatchSize];

        private Mesh clusterMesh;
        private Material forestMaterial;
        private Material mangroveMaterial;
        private Material trunkMaterial;

        public int ForestClusterCount => forestInstances.Count;
        public int MangroveClusterCount => mangroveInstances.Count;
        public int TotalClusterCount => forestInstances.Count + mangroveInstances.Count;

        public static bool IsForestMaskPixel(Color32 color)
        {
            return color.a > 127 &&
                   ((color.r == 43 && color.g == 91 && color.b == 48) ||
                    (color.r == 47 && color.g == 105 && color.b == 83));
        }

        private static bool IsMangroveMaskPixel(Color32 color)
        {
            return color.a > 127 && color.r == 47 && color.g == 105 && color.b == 83;
        }

        public void Rebuild(Mesh terrainMesh, Texture2D mask)
        {
            Clear();
            if (terrainMesh == null || mask == null || mask.width < 3 || mask.height < 3)
                return;
            Color32[] pixels;
            try
            {
                pixels = mask.GetPixels32();
            }
            catch (UnityException)
            {
                return;
            }

            Vector3[] vertices = terrainMesh.vertices;
            Vector3[] normals = terrainMesh.normals;
            int meshResolution = Mathf.RoundToInt(Mathf.Sqrt(vertices.Length));
            if (meshResolution < 2 ||
                meshResolution * meshResolution != vertices.Length ||
                normals == null ||
                normals.Length != vertices.Length)
                return;

            float pixelSpacing = terrainMesh.bounds.size.x / (mask.width - 1);
            if (pixelSpacing < 150f || pixelSpacing > MaximumPixelSpacing)
                return;

            float treeHeight = Mathf.Clamp(pixelSpacing * 0.42f, 400f, 1400f);
            int seed = ComputeMaskSeed(pixels);
            var forestCandidates = new List<Matrix4x4>();
            var mangroveCandidates = new List<Matrix4x4>();

            for (int y = 1; y < mask.height - 1; y++)
            {
                for (int x = 1; x < mask.width - 1; x++)
                {
                    Color32 color = pixels[y * mask.width + x];
                    bool mangrove = IsMangroveMaskPixel(color);
                    if (!mangrove && !IsForestMaskPixel(color))
                        continue;

                    uint hash = Hash(x, y, seed);
                    float jitterX = (Unit(hash) - 0.5f) * 0.60f;
                    float jitterY = (Unit(hash >> 8) - 0.5f) * 0.60f;
                    float sampleX = (x + jitterX) / (mask.width - 1) * (meshResolution - 1);
                    float sampleZ = (y + jitterY) / (mask.height - 1) * (meshResolution - 1);
                    Vector3 localPosition = SampleGrid(vertices, meshResolution, sampleX, sampleZ);
                    Vector3 localNormal = SampleGrid(normals, meshResolution, sampleX, sampleZ).normalized;
                    if (localNormal.y < 0.52f)
                        continue;

                    Vector3 localBasePosition = localPosition + localNormal * 3f;
                    float yaw = Unit(hash >> 16) * 360f;
                    float variation = 0.86f + Unit(hash >> 24) * 0.28f;
                    float height = treeHeight * variation;
                    Matrix4x4 instance = Matrix4x4.TRS(
                        localBasePosition,
                        Quaternion.Euler(0f, yaw, 0f),
                        new Vector3(height * 1.75f, height, height * 1.75f));

                    if (mangrove)
                        mangroveCandidates.Add(instance);
                    else
                        forestCandidates.Add(instance);
                }
            }

            LimitEvenly(forestCandidates, MaxInstancesPerBiome);
            LimitEvenly(mangroveCandidates, MaxInstancesPerBiome);
            if (forestCandidates.Count == 0 && mangroveCandidates.Count == 0)
                return;

            forestInstances.AddRange(forestCandidates);
            mangroveInstances.AddRange(mangroveCandidates);
        }

        public void Clear()
        {
            forestInstances.Clear();
            mangroveInstances.Clear();
        }

        private bool EnsureResources()
        {
            if (clusterMesh == null)
                clusterMesh = BuildClusterMesh();
            if (forestMaterial == null)
                forestMaterial = CreateMaterial(new Color(0.12f, 0.27f, 0.10f), "REGNARIS Forest Canopy");
            if (mangroveMaterial == null)
                mangroveMaterial = CreateMaterial(new Color(0.16f, 0.34f, 0.20f), "REGNARIS Mangrove Canopy");
            if (trunkMaterial == null)
                trunkMaterial = CreateMaterial(new Color(0.25f, 0.16f, 0.085f), "REGNARIS Tree Trunks");
            return clusterMesh != null && forestMaterial != null &&
                   mangroveMaterial != null && trunkMaterial != null;
        }

        private static Material CreateMaterial(Color color, string materialName)
        {
            Shader shader = Shader.Find("Universal Render Pipeline/Lit");
            if (shader == null)
                shader = Shader.Find("Standard");
            if (shader == null)
                return null;

            var material = new Material(shader) { name = materialName, enableInstancing = true };
            if (material.HasProperty("_BaseColor"))
                material.SetColor("_BaseColor", color);
            if (material.HasProperty("_Color"))
                material.SetColor("_Color", color);
            if (material.HasProperty("_Smoothness"))
                material.SetFloat("_Smoothness", 0.12f);
            if (material.HasProperty("_Metallic"))
                material.SetFloat("_Metallic", 0f);
            material.renderQueue = 2450;
            return material;
        }

        private void OnWillRenderObject()
        {
            Camera camera = Camera.current;
            if (camera == null || TotalClusterCount == 0 || !EnsureResources())
                return;

            DrawInstances(forestInstances, forestMaterial, 0, camera);
            DrawInstances(mangroveInstances, mangroveMaterial, 0, camera);
            DrawInstances(forestInstances, trunkMaterial, 1, camera);
            DrawInstances(mangroveInstances, trunkMaterial, 1, camera);
        }

        private void DrawInstances(List<Matrix4x4> instances, Material material, int subMesh, Camera camera)
        {
            if (material == null || instances.Count == 0)
                return;

            Matrix4x4 localToWorld = transform.localToWorldMatrix;
            for (int start = 0; start < instances.Count; start += MaxBatchSize)
            {
                int count = Mathf.Min(MaxBatchSize, instances.Count - start);
                for (int i = 0; i < count; i++)
                    batchMatrices[i] = localToWorld * instances[start + i];
                Graphics.DrawMeshInstanced(
                    clusterMesh, subMesh, material, batchMatrices, count, null,
                    ShadowCastingMode.Off, false, gameObject.layer, camera, LightProbeUsage.Off, null);
            }
        }

        private static Mesh BuildClusterMesh()
        {
            var vertices = new List<Vector3>(160);
            var foliage = new List<int>(240);
            var trunks = new List<int>(48);
            AddConifer(vertices, foliage, trunks, -0.25f, 0.02f, 0.78f, 0.22f);
            AddConifer(vertices, foliage, trunks, 0.12f, 0.18f, 1.00f, 0.27f);
            AddConifer(vertices, foliage, trunks, 0.25f, -0.18f, 0.82f, 0.22f);
            AddConifer(vertices, foliage, trunks, -0.05f, -0.25f, 0.72f, 0.20f);

            var mesh = new Mesh { name = "REGNARIS Low-Poly Forest Cluster" };
            mesh.subMeshCount = 2;
            mesh.SetVertices(vertices);
            mesh.SetTriangles(foliage, 0);
            mesh.SetTriangles(trunks, 1);
            mesh.RecalculateNormals();
            mesh.RecalculateBounds();
            return mesh;
        }

        private static void AddConifer(
            List<Vector3> vertices, List<int> foliage, List<int> trunks,
            float centerX, float centerZ, float height, float radius)
        {
            AddCylinder(vertices, trunks, centerX, centerZ, height * 0.035f, height * 0.30f, 5);
            AddCone(vertices, foliage, centerX, centerZ, height * 0.16f, height * 0.98f, radius, 6);
            AddCone(vertices, foliage, centerX, centerZ, height * 0.35f, height * 0.82f, radius * 0.78f, 6);
            AddCone(vertices, foliage, centerX, centerZ, height * 0.53f, height * 0.68f, radius * 0.55f, 6);
        }

        private static void AddCone(
            List<Vector3> vertices, List<int> triangles,
            float centerX, float centerZ, float baseY, float apexY, float radius, int sides)
        {
            int first = vertices.Count;
            for (int side = 0; side < sides; side++)
            {
                float angle = side * Mathf.PI * 2f / sides;
                vertices.Add(new Vector3(centerX + Mathf.Cos(angle) * radius, baseY,
                    centerZ + Mathf.Sin(angle) * radius));
            }

            int apex = vertices.Count;
            vertices.Add(new Vector3(centerX, apexY, centerZ));
            for (int side = 0; side < sides; side++)
            {
                int next = (side + 1) % sides;
                triangles.Add(first + side);
                triangles.Add(apex);
                triangles.Add(first + next);
            }
        }

        private static void AddCylinder(
            List<Vector3> vertices, List<int> triangles,
            float centerX, float centerZ, float radius, float height, int sides)
        {
            int first = vertices.Count;
            for (int side = 0; side < sides; side++)
            {
                float angle = side * Mathf.PI * 2f / sides;
                float x = centerX + Mathf.Cos(angle) * radius;
                float z = centerZ + Mathf.Sin(angle) * radius;
                vertices.Add(new Vector3(x, 0f, z));
                vertices.Add(new Vector3(x, height, z));
            }

            for (int side = 0; side < sides; side++)
            {
                int current = first + side * 2;
                int next = first + ((side + 1) % sides) * 2;
                triangles.Add(current);
                triangles.Add(current + 1);
                triangles.Add(next + 1);
                triangles.Add(current);
                triangles.Add(next + 1);
                triangles.Add(next);
            }
        }

        private static Vector3 SampleGrid(Vector3[] values, int resolution, float x, float z)
        {
            int x0 = Mathf.Clamp(Mathf.FloorToInt(x), 0, resolution - 1);
            int z0 = Mathf.Clamp(Mathf.FloorToInt(z), 0, resolution - 1);
            int x1 = Mathf.Min(x0 + 1, resolution - 1);
            int z1 = Mathf.Min(z0 + 1, resolution - 1);
            float tx = Mathf.Clamp01(x - x0);
            float tz = Mathf.Clamp01(z - z0);
            Vector3 south = Vector3.Lerp(values[z0 * resolution + x0], values[z0 * resolution + x1], tx);
            Vector3 north = Vector3.Lerp(values[z1 * resolution + x0], values[z1 * resolution + x1], tx);
            return Vector3.Lerp(south, north, tz);
        }

        private static int ComputeMaskSeed(Color32[] pixels)
        {
            unchecked
            {
                uint hash = 2166136261u;
                for (int i = 0; i < pixels.Length; i += 31)
                {
                    Color32 color = pixels[i];
                    hash = (hash ^ color.r) * 16777619u;
                    hash = (hash ^ color.g) * 16777619u;
                    hash = (hash ^ color.b) * 16777619u;
                }
                return (int)hash;
            }
        }

        private static uint Hash(int x, int y, int seed)
        {
            unchecked
            {
                uint value = (uint)(x * 73856093 ^ y * 19349663 ^ seed);
                value ^= value >> 13;
                value *= 1274126177u;
                value ^= value >> 16;
                return value;
            }
        }

        private static float Unit(uint value) => (value & 0x00FFFFFFu) / 16777215f;

        private static void LimitEvenly(List<Matrix4x4> values, int maximum)
        {
            if (values.Count <= maximum)
                return;
            var limited = new List<Matrix4x4>(maximum);
            for (int i = 0; i < maximum; i++)
                limited.Add(values[(int)((long)i * values.Count / maximum)]);
            values.Clear();
            values.AddRange(limited);
        }

        private void OnDestroy()
        {
            DestroyOwned(clusterMesh);
            DestroyOwned(forestMaterial);
            DestroyOwned(mangroveMaterial);
            DestroyOwned(trunkMaterial);
        }

        private static void DestroyOwned(Object value)
        {
            if (value == null)
                return;
            if (Application.isPlaying)
                Destroy(value);
            else
                DestroyImmediate(value);
        }
    }
}
