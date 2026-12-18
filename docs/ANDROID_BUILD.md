# Android build and CI

The GitHub Actions workflow is `.github/workflows/ci.yml`.

## Request a build from a push

A push commit whose message contains `[build]` runs:
1. Python and project validation.
2. Unity Personal licence check.
3. Unity EditMode tests, when the licence is ready.
4. ARM64 Android APK build, when the licence is ready and Unity tests pass.

## Required repository secrets

The Unity jobs require these GitHub Actions secrets:

- `UNITY_LICENSE`: the Unity Personal licence file content.
- `UNITY_EMAIL`: the Unity account email.
- `UNITY_PASSWORD`: the Unity account password.

Do not put these values in source files or commit them to the repository.

## Output

A successful Android job uploads an artifact named `REGNARIS-development-APK`.
The artifact contains `Builds/Android/REGNARIS-development.apk` and is retained for seven days.

A green Python validation job alone does not mean that Unity tests ran or that an APK exists. Check the Unity and Android job results before treating a build as complete.
