"""The local-rescue input route stays split by capture, identity, and closeout roles."""

from __future__ import annotations

import ast
import unittest
from pathlib import Path

import pytest

from kicad_tooling.hwrepo import discovery
from kicad_tooling.hwrepo.project_config_projection import build_project_config, project_record

pytestmark = pytest.mark.architecture

ROOT = Path(__file__).resolve().parents[1]
MODULES = (
    "kicad_tooling/hwrepo/project_config_projection.py",
    "kicad_tooling/hwrepo/rescue_input_capture.py",
    "kicad_tooling/hwrepo/rescue_input_identity.py",
    "kicad_tooling/hwrepo/rescue_input_identity_models.py",
    "kicad_tooling/hwrepo/rescue_input_closeout.py",
)


class RescueInputIdentityArchitectureTests(unittest.TestCase):
    def test_new_owners_remain_below_the_review_size_threshold(self) -> None:
        for relative in MODULES:
            with self.subTest(module=relative):
                source = (ROOT / relative).read_text(encoding="utf-8")
                self.assertLess(len(source.splitlines()), 500)

    def test_project_config_projection_stays_pure_and_compatibly_adapted(self) -> None:
        path = ROOT / "kicad_tooling/hwrepo/project_config_projection.py"
        tree = ast.parse(path.read_text(encoding="utf-8"))
        imported_modules = {
            node.module
            for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom) and node.level > 0 and node.module is not None
        }
        self.assertEqual(
            imported_modules,
            {"contracts", "model_primitives", "project_models"},
        )
        self.assertIs(discovery._build_project_config, build_project_config)
        self.assertIs(discovery._project_record, project_record)

    def test_selected_rescue_capture_does_not_import_global_registry_services(self) -> None:
        path = ROOT / "kicad_tooling/hwrepo/rescue_input_capture.py"
        tree = ast.parse(path.read_text(encoding="utf-8"))
        names = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
        self.assertTrue(names.isdisjoint({"load_registry", "load_registry_snapshot"}))
        self.assertNotIn("ProjectRegistrySnapshot", names)


if __name__ == "__main__":
    unittest.main()
