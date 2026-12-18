using System.Collections.Generic;
using Regnaris.Terrain;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.InputSystem.Controls;

namespace Regnaris.CameraSystem
{
    /// <summary>
    /// Touch, pen, and mouse controls for the hybrid world camera.
    /// Two-finger movement changes zoom. One-finger movement pans the map.
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class HybridMapInputController : MonoBehaviour
    {
        [SerializeField] private HybridProjectionCamera cameraController;
        [SerializeField] private TerrainTileStreamingController terrainStreamer;
        [SerializeField, Range(0.0001f, 0.02f)] private float pinchSensitivity = 0.0025f;
        [SerializeField, Range(0.001f, 0.2f)] private float mouseWheelSensitivity = 0.035f;
        [SerializeField] private bool enableMouse = true;

        private readonly List<TouchControl> activeTouches = new List<TouchControl>(4);
        private Vector2 previousSingleTouch;
        private float previousPinchDistance;
        private Vector2 previousMousePosition;
        private bool hasSingleTouch;
        private bool hasPinch;
        private bool hasMousePosition;

        public void Configure(
            HybridProjectionCamera mapCamera,
            TerrainTileStreamingController streamer)
        {
            cameraController = mapCamera;
            terrainStreamer = streamer;
        }

        private void Update()
        {
            if (cameraController == null || terrainStreamer == null)
                return;

            if (HandleTouchscreen())
                return;

            hasSingleTouch = false;
            hasPinch = false;

            if (enableMouse)
                HandleMouse();
        }

        private bool HandleTouchscreen()
        {
            Touchscreen touchscreen = Touchscreen.current;
            if (touchscreen == null)
                return false;

            activeTouches.Clear();
            var touches = touchscreen.touches;

            for (int i = 0; i < touches.Count; i++)
            {
                TouchControl touch = touches[i];
                if (touch.press.isPressed)
                    activeTouches.Add(touch);
            }

            if (activeTouches.Count == 0)
                return false;

            hasMousePosition = false;

            if (activeTouches.Count >= 2)
            {
                TouchControl first = activeTouches[0];
                TouchControl second = activeTouches[1];
                Vector2 firstPosition = first.position.ReadValue();
                Vector2 secondPosition = second.position.ReadValue();
                float distance = Vector2.Distance(firstPosition, secondPosition);

                bool began =
                    first.phase.ReadValue() == UnityEngine.InputSystem.TouchPhase.Began ||
                    second.phase.ReadValue() == UnityEngine.InputSystem.TouchPhase.Began;

                if (began || !hasPinch)
                {
                    previousPinchDistance = distance;
                    hasPinch = true;
                    hasSingleTouch = false;
                    return true;
                }

                float pinchDelta = distance - previousPinchDistance;
                previousPinchDistance = distance;

                if (Mathf.Abs(pinchDelta) > 0.01f)
                {
                    cameraController.SetZoom(
                        cameraController.Zoom01 + pinchDelta * pinchSensitivity);
                    RefreshTerrainView();
                }

                return true;
            }

            hasPinch = false;
            TouchControl singleTouch = activeTouches[0];
            Vector2 position = singleTouch.position.ReadValue();
            UnityEngine.InputSystem.TouchPhase phase = singleTouch.phase.ReadValue();

            if (phase == UnityEngine.InputSystem.TouchPhase.Began || !hasSingleTouch)
            {
                previousSingleTouch = position;
                hasSingleTouch = true;
                return true;
            }

            if (phase == UnityEngine.InputSystem.TouchPhase.Moved)
            {
                Vector2 delta = position - previousSingleTouch;
                previousSingleTouch = position;

                if (delta.sqrMagnitude > 0f)
                {
                    cameraController.PanByScreenDelta(delta, Screen.height);
                    RefreshTerrainView();
                }
            }

            return true;
        }

        private void HandleMouse()
        {
            Mouse mouse = Mouse.current;
            if (mouse == null)
                return;

            Vector2 currentPosition = mouse.position.ReadValue();

            if (mouse.leftButton.wasPressedThisFrame)
            {
                previousMousePosition = currentPosition;
                hasMousePosition = true;
            }

            if (mouse.leftButton.isPressed)
            {
                if (hasMousePosition)
                {
                    Vector2 delta = currentPosition - previousMousePosition;
                    if (delta.sqrMagnitude > 0f)
                    {
                        cameraController.PanByScreenDelta(delta, Screen.height);
                        RefreshTerrainView();
                    }
                }

                previousMousePosition = currentPosition;
                hasMousePosition = true;
            }
            else
            {
                hasMousePosition = false;
            }

            float scroll = mouse.scroll.ReadValue().y;
            if (Mathf.Abs(scroll) > 0.01f)
            {
                float normalizedScroll = Mathf.Clamp(scroll / 120f, -3f, 3f);
                cameraController.SetZoom(
                    cameraController.Zoom01 + normalizedScroll * mouseWheelSensitivity);
                RefreshTerrainView();
            }
        }

        private void RefreshTerrainView()
        {
            terrainStreamer.RefreshViewFromCamera();
        }

        private void OnDisable()
        {
            activeTouches.Clear();
            hasSingleTouch = false;
            hasPinch = false;
            hasMousePosition = false;
        }
    }
}
