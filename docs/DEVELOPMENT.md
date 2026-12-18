# Development and CI

## Local setup
- Unity Editor 6000.7.0f1
- Packages in Packages/manifest.json resolved successfully (Burst 1.8.31, Input System 6.7.0, URP 17.7.0)
- Android Build Support with Android SDK, NDK, and OpenJDK
- Git LFS for large raster and binary assets
- Python 3.10 or newer

Open the repository root in Unity Hub. Let Package Manager resolve the pinned URP dependency. Run the two project setup menu items documented in the root README.

## Python checks
Run these commands from the repository root:

```bash
python -m unittest discover -s Tools/geodata/tests -v
python Tools/geodata/validate_manifest.py Data/Manifests/world-terrain.json
python Tools/ci/validate_project.py
```

## GitLab Runner requirements
The default validation job uses a Python container and can run on a standard Docker-capable shared runner.

The manual Android job uses the tag unity-android. The matching runner must have:
- Unity Editor 6000.7.0f1
- Android Build Support, SDK, NDK, and OpenJDK
- a valid Unity license available to batch mode
- enough disk space for the Unity Library cache and Android build output

Set UNITY_EDITOR_PATH as a protected CI/CD variable. It must point to the Unity Editor executable on that runner. Do not place the Unity license, passwords, signing keys, or keystores in repository files.

## Branch policy
Keep main buildable. Use short-lived feature branches. Merge changes only after the validation pipeline passes. Do not commit generated Unity cache folders or local credentials.
