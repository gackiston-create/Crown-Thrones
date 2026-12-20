using UnityEngine;

namespace Regnaris.CameraSystem
{
    /// <summary>
    /// Blends one camera projection matrix from orthographic to true perspective.
    /// Zoom is normalized so gesture input can be implemented independently.
    /// </summary>
    [DisallowMultipleComponent]
    [RequireComponent(typeof(Camera))]
    public sealed class HybridProjectionCamera : MonoBehaviour
    {
        [SerializeField] private Camera controlledCamera;
        [SerializeField] private Vector3 focusPoint;
        [SerializeField, Range(0f, 1f)] private float zoom01;
        [SerializeField, Min(1f)] private float globalOrthographicHalfHeight = 12000000f;
        [SerializeField, Min(0.1f)] private float localOrthographicHalfHeight = 250f;
        [SerializeField, Range(20f, 80f)] private float perspectiveFieldOfView = 48f;
        [SerializeField, Range(0f, 1f)] private float perspectiveStartZoom = 0.78f;
        [SerializeField, Range(0f, 1f)] private float perspectiveFullZoom = 0.98f;
        [SerializeField, Range(0, 24)] private int maximumTileZoom = 11;
        [SerializeField, Range(45f, 90f)] private float orthographicPitch = 90f;
        [SerializeField, Range(0f, 89f)] private float cameraPitch = 55f;
        [SerializeField] private float cameraYaw;
        [SerializeField, Min(0.01f)] private float minimumNearClip = 0.1f;
        [SerializeField, Min(100f)] private float maximumFarClip = 50000000f;
        [SerializeField, Range(0.005f, 0.2f)] private float nearClipDistanceFraction = 0.02f;
        [SerializeField, Min(0f)] private float terrainReliefCeiling = 9000f;

        public float Zoom01
        {
            get => zoom01;
            set => zoom01 = Mathf.Clamp01(value);
        }

        public float ProjectionBlend { get; private set; }

        public Vector3 FocusPoint
        {
            get => focusPoint;
            set => focusPoint = value;
        }

        public float CurrentHalfHeight =>
            EvaluateHalfHeight(zoom01);

        public int MaximumTileZoom => Mathf.Clamp(maximumTileZoom, 0, 24);

        public int EstimatedTileZoom =>
            Mathf.Clamp(Mathf.RoundToInt(zoom01 * MaximumTileZoom), 0, MaximumTileZoom);

        public float TerrainReliefCeiling
        {
            get => terrainReliefCeiling;
            set => terrainReliefCeiling = Mathf.Max(0f, value);
        }

        public float CameraYaw
        {
            get => cameraYaw;
            set
            {
                cameraYaw = value;
                ApplyProjection();
            }
        }

        public float MaximumFarClip
        {
            get => maximumFarClip;
            set
            {
                maximumFarClip = Mathf.Max(100f, value);
                ApplyProjection();
            }
        }

        public float CameraPitch
        {
            get => cameraPitch;
            set
            {
                cameraPitch = Mathf.Clamp(value, 0f, 89f);
                ApplyProjection();
            }
        }

        public float CurrentAspect => ResolveAspect();

        private float ResolveAspect()
        {
            if (controlledCamera != null)
            {
                int width = controlledCamera.pixelWidth;
                int height = controlledCamera.pixelHeight;
                if (width > 0 && height > 0) return Mathf.Max(0.1f, (float)width / height);
                return Mathf.Max(0.1f, controlledCamera.aspect);
            }
            return Mathf.Max(0.1f, (float)Screen.width / Mathf.Max(1, Screen.height));
        }

        private float EvaluateHalfHeight(float normalizedZoom)
        {
            float globalLog = Mathf.Log(Mathf.Max(1f, globalOrthographicHalfHeight));
            float localLog = Mathf.Log(Mathf.Max(0.1f, localOrthographicHalfHeight));
            return Mathf.Exp(Mathf.Lerp(globalLog, localLog, Mathf.Clamp01(normalizedZoom)));
        }

        public void ConfigureTileZoomRange(int maximumAvailableZoom)
        {
            maximumTileZoom = Mathf.Clamp(maximumAvailableZoom, 0, 24);
            localOrthographicHalfHeight =
                globalOrthographicHalfHeight / Mathf.Pow(2f, maximumTileZoom);
            localOrthographicHalfHeight = Mathf.Max(0.1f, localOrthographicHalfHeight);
            ApplyProjection();
        }

        public void SetZoomForTileLevel(int tileZoom)
        {
            tileZoom = Mathf.Clamp(tileZoom, 0, MaximumTileZoom);
            SetZoom(MaximumTileZoom == 0 ? 0f : (float)tileZoom / MaximumTileZoom);
        }

        private void Awake()
        {
            if (controlledCamera == null)
                controlledCamera = GetComponent<Camera>();
        }

        private void LateUpdate()
        {
            ApplyProjection();
        }

        public void Configure(Vector3 target, float initialZoom, float globalHalfHeight, float localHalfHeight)
        {
            focusPoint = target;
            zoom01 = Mathf.Clamp01(initialZoom);
            globalOrthographicHalfHeight = Mathf.Max(1f, globalHalfHeight);
            localOrthographicHalfHeight = Mathf.Max(0.1f, localHalfHeight);
            if (controlledCamera == null) controlledCamera = GetComponent<Camera>();
            ApplyProjection();
        }

        public void SetZoom(float normalizedZoom)
        {
            Zoom01 = normalizedZoom;
            ApplyProjection();
        }

        public void SetFocus(Vector3 target)
        {
            focusPoint = target;
            ApplyProjection();
        }

        public void PanByScreenDelta(Vector2 screenDelta, int screenHeight)
        {
            if (screenHeight <= 0)
                return;

            Vector3 rightOnGround =
                Vector3.ProjectOnPlane(transform.right, Vector3.up).normalized;
            Vector3 upOnGround =
                Vector3.ProjectOnPlane(transform.up, Vector3.up).normalized;

            float unitsPerPixel = (2f * CurrentHalfHeight) / screenHeight;
            focusPoint -= (rightOnGround * screenDelta.x + upOnGround * screenDelta.y) *
                          unitsPerPixel;
            ApplyProjection();
        }

        /// <summary>
        /// Moves the camera focus when the projected world origin changes.
        /// Pass the positive origin delta (new origin minus old origin).
        /// </summary>
        public void ApplyWorldOriginShift(Vector3 originDelta)
        {
            focusPoint -= originDelta;
            ApplyProjection();
        }

        private void ApplyProjection()
        {
            if (controlledCamera == null) return;

            float halfHeight = EvaluateHalfHeight(zoom01);
            float transition = Mathf.InverseLerp(
                perspectiveStartZoom,
                Mathf.Max(perspectiveStartZoom + 0.001f, perspectiveFullZoom),
                zoom01);
            ProjectionBlend = Mathf.SmoothStep(0f, 1f, transition);

            controlledCamera.orthographic = false;
            controlledCamera.fieldOfView = perspectiveFieldOfView;
            float effectivePitch = Mathf.Lerp(orthographicPitch, cameraPitch, ProjectionBlend);
            transform.rotation = Quaternion.Euler(effectivePitch, cameraYaw, 0f);

            float fovRadians = perspectiveFieldOfView * Mathf.Deg2Rad;
            float perspectiveDistance = halfHeight / Mathf.Tan(fovRadians * 0.5f);
            transform.position = focusPoint - (transform.forward * perspectiveDistance);

            float aspect = ResolveAspect();
            float halfWidth = halfHeight * aspect;
            float fractionalNear = perspectiveDistance * nearClipDistanceFraction;
            float cameraHeight = Mathf.Max(0f, transform.position.y);
            float clearance = cameraHeight - terrainReliefCeiling;
            float ceilingLimitedNear = clearance > 0f
                ? Mathf.Max(minimumNearClip, clearance * 0.5f)
                : minimumNearClip;
            float nearClip = Mathf.Max(minimumNearClip, Mathf.Min(fractionalNear, ceilingLimitedNear));
            float farClip = Mathf.Min(
                maximumFarClip,
                Mathf.Max(nearClip + 100f, perspectiveDistance + (halfHeight * 2.5f)));

            controlledCamera.nearClipPlane = nearClip;
            controlledCamera.farClipPlane = farClip;

            Matrix4x4 orthographic = Matrix4x4.Ortho(
                -halfWidth, halfWidth, -halfHeight, halfHeight, nearClip, farClip);
            Matrix4x4 perspective = Matrix4x4.Perspective(
                perspectiveFieldOfView, aspect, nearClip, farClip);
            controlledCamera.projectionMatrix =
                LerpMatrix(orthographic, perspective, ProjectionBlend);
        }

        private static Matrix4x4 LerpMatrix(Matrix4x4 from, Matrix4x4 to, float t)
        {
            Matrix4x4 result = new Matrix4x4();
            for (int i = 0; i < 16; i++)
                result[i] = Mathf.Lerp(from[i], to[i], t);
            return result;
        }

        private void OnDisable()
        {
            if (controlledCamera != null)
                controlledCamera.ResetProjectionMatrix();
        }

        private void OnValidate()
        {
            zoom01 = Mathf.Clamp01(zoom01);
            perspectiveFullZoom = Mathf.Max(perspectiveStartZoom + 0.001f, perspectiveFullZoom);
            globalOrthographicHalfHeight = Mathf.Max(1f, globalOrthographicHalfHeight);
            localOrthographicHalfHeight = Mathf.Max(0.1f, localOrthographicHalfHeight);
            maximumFarClip = Mathf.Max(100f, maximumFarClip);
            terrainReliefCeiling = Mathf.Max(0f, terrainReliefCeiling);
            minimumNearClip = Mathf.Clamp(minimumNearClip, 0.01f, maximumFarClip * 0.01f);
        }
    }
}
