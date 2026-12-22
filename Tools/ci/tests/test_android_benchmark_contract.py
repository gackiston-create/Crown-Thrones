from __future__ import annotations

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]


class AndroidBenchmarkContractTests(unittest.TestCase):
    def read(self, relative: str) -> str:
        path = ROOT / relative
        self.assertTrue(path.is_file(), f"required benchmark file is missing: {relative}")
        return path.read_text(encoding="utf-8")

    def test_development_apk_enables_development_build_flags(self) -> None:
        source = self.read("Assets/Regnaris/Editor/CiBuild.cs")
        self.assertIn("BuildOptions.StrictMode | BuildOptions.Development", source)

    def test_bootstrap_attaches_benchmark_only_to_development_builds(self) -> None:
        source = self.read("Assets/Regnaris/Runtime/Bootstrap/RegnarisWorldBootstrap.cs")
        self.assertIn("#if UNITY_EDITOR || DEVELOPMENT_BUILD", source)
        self.assertIn("if (Debug.isDebugBuild)", source)
        self.assertIn("gameObject.AddComponent<WorldRuntimeBenchmark>()", source)
        self.assertIn("benchmark.Configure(hybridCamera, streaming, profile)", source)

    def test_camera_route_measures_far_to_near_and_back(self) -> None:
        source = self.read("Assets/Regnaris/Runtime/Performance/WorldRuntimeBenchmark.cs")
        self.assertIn("Mathf.Repeat(elapsedSeconds / leg, 2f)", source)
        self.assertIn("Mathf.SmoothStep(0f, 1f, travel)", source)
        self.assertIn("hybridCamera.SetZoom(zoom)", source)
        self.assertIn("terrainStreamer.RefreshViewFromCamera()", source)

    def test_json_and_text_reports_cover_required_metrics(self) -> None:
        source = self.read("Assets/Regnaris/Runtime/Performance/WorldRuntimeBenchmark.cs")
        for token in (
            "deviceModel",
            "averageFps",
            "onePercentLowFps",
            "averageFrameTimeMs",
            "managedMemoryDeltaBytes",
            "activeMeshTriangles",
            "activeMeshMemoryBytes",
            "loadedTextureMemoryBytes",
            "averageTileLoadMsDuringRun",
            "thermalStatusAtEnd",
            'Path.Combine(root, "benchmark-" + stamp + ".json")',
            'Path.Combine(root, "benchmark-" + stamp + ".txt")',
        ):
            self.assertIn(token, source)

    def test_streamer_exports_end_to_end_tile_load_metrics(self) -> None:
        source = self.read("Assets/Regnaris/Runtime/Streaming/TerrainTileStreamingController.cs")
        for token in (
            "CompletedTileLoadCount",
            "TotalTileLoadMilliseconds",
            "AverageTileLoadMilliseconds",
            "LastTileLoadMilliseconds",
            "RecordTileLoadCompleted(key)",
        ):
            self.assertIn(token, source)

    def test_quality_tiers_have_distinct_resident_and_render_budgets(self) -> None:
        source = self.read("Assets/Regnaris/Runtime/Performance/WorldRuntimeProfile.cs")
        for token in (
            "ConfigureRuntimeBudget(1, 1, 1, 9)",
            "ConfigureRuntimeBudget(1, 2, 2, 10)",
            "ConfigureRuntimeBudget(1, 3, 3, 11)",
            "shadowDistance = 35f",
            "shadowDistance = 60f",
            "shadowDistance = 90f",
            "antiAliasing = 0",
            "antiAliasing = 2",
        ):
            self.assertIn(token, source)

    def test_persian_user_guide_documents_apk_and_report_retrieval(self) -> None:
        source = self.read("docs/ANDROID_BENCHMARK_FA.md")
        for token in (
            "REGNARIS-development-APK",
            "Run camera + streaming benchmark",
            "REGNARIS-Benchmark",
            "benchmark-",
            "adb pull",
        ):
            self.assertIn(token, source)


if __name__ == "__main__":
    unittest.main()
