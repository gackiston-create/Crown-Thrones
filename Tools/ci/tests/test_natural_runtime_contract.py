#!/usr/bin/env python3
"""Tests for natural runtime wiring checks."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "Tools" / "ci"))

from validate_project import validate_natural_runtime  # noqa: E402


class NaturalRuntimeContractTests(unittest.TestCase):
    def test_repository_natural_runtime_is_wired(self) -> None:
        self.assertEqual(validate_natural_runtime(ROOT), [])

    def test_missing_runtime_files_are_reported(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            errors = validate_natural_runtime(Path(temporary))
            self.assertGreaterEqual(len(errors), 5)
            self.assertTrue(any("NaturalLandCoverTileLoader.cs" in error for error in errors))

    def test_build_shader_materials_are_referenced_by_startup_scene(self) -> None:
        from validate_project import validate_build_shader_references

        self.assertEqual(validate_build_shader_references(ROOT), [])

    def test_unity_build_automation_pre_export_hook_is_ready(self) -> None:
        from validate_project import validate_unity_build_automation_hook

        self.assertEqual(validate_unity_build_automation_hook(ROOT), [])

    def test_workflow_uses_stable_hosted_runners(self) -> None:
        from validate_project import validate_workflow_runner_stability

        self.assertEqual(validate_workflow_runner_stability(ROOT), [])


if __name__ == "__main__":
    unittest.main()
