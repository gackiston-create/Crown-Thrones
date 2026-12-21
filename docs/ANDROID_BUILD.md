# Android build and CI

The GitHub Actions workflow is `.github/workflows/ci.yml`.

The GitHub Actions workflow uses the pinned `ubuntu-24.04` runner image. The terrain and natural-world data jobs have an explicit six-hour timeout.

## Request a build from a push

A push commit whose message contains `[build]` runs project validation, both global data pipelines, the Unity Personal credential check, and the ARM64 Android APK build. The APK uses GameCI's Personal account activation when the email and password are present. EditMode tests run when the optional legacy ULF secret is also present; the APK waits for those tests when they run, and proceeds when that test job is skipped.

Other data triggers are available: `[natural]` rebuilds only the natural-world layers, while `[data]` rebuilds both terrain and natural-world datasets. You can also start the workflow manually and select `build_android`, `build_world_data`, or `build_natural_data`.

A push commit with `[license-check]` runs only the Unity Personal secret-presence check. It does not run Unity tests or create an Android build.

## Required repository secrets

The Android APK build requires these GitHub Actions secrets:

- `UNITY_EMAIL`: the Unity account email.
- `UNITY_PASSWORD`: the Unity account password.

Optional:

- `UNITY_LICENSE`: legacy ULF file content. The current APK path can activate a Personal seat using email/password without this file. The EditMode test job still uses the ULF-based runner and runs only when all three secrets are present.

Do not put these values in source files or commit them to the repository.

## Output

A successful Android job uploads an artifact named `REGNARIS-development-APK`.
The artifact contains `Builds/Android/REGNARIS-development.apk` and is retained for 30 days.

A green Python validation job alone does not mean that Unity tests ran or that an APK exists. Check the Unity and Android job results before treating a build as complete.

## Unity Build Automation alternative

The project also includes a Unity Build Automation pre-export hook:
`Regnaris.Editor.CiBuild.PrepareForUnityBuildAutomation`

For an Android target in the Unity Dashboard, set the Unity version to `6000.7.0f1`, select the `main` branch, and set **Advanced settings > Script Hooks > Pre-Export Method** to that method name. The hook generates the startup scene, creates the URP assets, selects IL2CPP and ARM64, and selects APK output instead of AAB.

This is an alternative cloud-build route. It still needs a Unity Dashboard project and a source-control connection. Unity's public setup guides do not clearly state whether a Personal account can use this path without a separate Editor activation step. Confirm the first cloud build before treating it as a license workaround.

Important: the production terrain and natural-world data are stored as GitHub Actions artifacts, not in the repository. UBA does not automatically receive those artifacts. Do not use this route for a playable-world build until the verified data bundles are published to a stable download location and a UBA pre-build step downloads them into `Assets/StreamingAssets`.


## Android Gradle plugin resolution

The lightweight CI build uses `Assets/Plugins/Android/settingsTemplate.gradle`. It keeps Google's, Maven Central's, and the Gradle Plugin Portal repositories, and maps the Android application/library plugin IDs directly to the published `com.android.tools.build:gradle` module. This avoids a plugin-marker resolution failure observed with Unity 6000.7.0f1 / Gradle 9.3.1 on the hosted runner.

`Regnaris.Editor.CiBuild.PrepareForUnityBuildAutomation` enables this custom settings template for the Android build. The template retains Unity's required `launcher`, `unityLibrary`, and `**INCLUDES**` entries.
