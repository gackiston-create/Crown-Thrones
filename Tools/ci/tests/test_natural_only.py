from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from validate_natural_only import find_forbidden_names


class NaturalOnlyValidationTests(unittest.TestCase):
    def test_natural_objects_are_allowed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "World.prefab").write_text(
                "m_Name: Alpine Ridge\n", encoding="utf-8"
            )
            (root / "World.cs").write_text(
                'new GameObject("Natural Forest");', encoding="utf-8"
            )
            self.assertEqual(find_forbidden_names(root), [])

    def test_human_made_scene_objects_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "World.prefab").write_text(
                "m_Name: Village Center\n", encoding="utf-8"
            )
            (root / "World.cs").write_text(
                'new GameObject("Mountain Road");', encoding="utf-8"
            )
            roads = root / "Roads"
            roads.mkdir()
            (roads / "Natural.png").write_bytes(b"")
            violations = find_forbidden_names(root)
            self.assertEqual(len(violations), 3)
            self.assertTrue(any("Village Center" in item for item in violations))
            self.assertTrue(any("Mountain Road" in item for item in violations))
            self.assertTrue(any("Roads" in item for item in violations))

    def test_runtime_name_assignment_is_checked(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "World.cs").write_text(
                'obj.name = "Airport";', encoding="utf-8"
            )
            self.assertEqual(len(find_forbidden_names(root)), 1)


if __name__ == "__main__":
    unittest.main()
