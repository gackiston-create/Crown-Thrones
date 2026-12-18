# Android build and CI

The GitHub Actions workflow is `.github/workflows/ci.yml`.

## Request a build from a push

A push commit whose message contains `[build]` runs project validation, both global data pipelines, the Unity Personal licence check, Unity EditMode tests, and the ARM64 Android APK build. The Unity and APK jobs run only when the license is ready and the tests pass.

Other data triggers are available: `[natural]` rebuilds only the natural-world layers, while `[data]` rebuilds both terrain and natural-world datasets. You can also start the workflow manually and select `build_android`, `build_world_data`, or `build_natural_data`.

A push commit with `[license-check]` runs only the Unity Personal secret-presence check. It does not run Unity tests or create an Android build.

## Required repository secrets

The Unity jobs require these GitHub Actions secrets:

- `UNITY_LICENSE`: the Unity Personal licence file content.
- `UNITY_EMAIL`: the Unity account email.
- `UNITY_PASSWORD`: the Unity account password.

Do not put these values in source files or commit them to the repository.

## Output

A successful Android job uploads an artifact named `REGNARIS-development-APK`.
The artifact contains `Builds/Android/REGNARIS-development.apk` and is retained for 30 days.

A green Python validation job alone does not mean that Unity tests ran or that an APK exists. Check the Unity and Android job results before treating a build as complete.
