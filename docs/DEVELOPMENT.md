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

## GitHub Actions

The active workflow is `.github/workflows/ci.yml`. It uses GitHub-hosted runners.

- `[natural]` builds the global natural-world overlay.
- `[data]` builds terrain and natural-world datasets.
- `[build]` validates the project, builds both datasets, runs Unity EditMode tests, and builds the ARM64 Android APK when license secrets are available.
- Manual workflow dispatch can select the Android build or either data pipeline.

The Android APK workflow requires two repository Actions secrets:
- `UNITY_EMAIL`: Unity account email.
- `UNITY_PASSWORD`: Unity account password.

The optional `UNITY_LICENSE` secret contains a legacy `.ulf` file and enables the separate EditMode test job. The APK build uses Personal account activation without requiring that file.

Do not put license data, passwords, signing keys, or keystores in repository files. Do not send account passwords in chat.

## Branch policy
Keep main buildable. Use short-lived feature branches. Merge changes only after the validation pipeline passes. Do not commit generated Unity cache folders or local credentials.
