"""Guard the shared simulation-case projection owner and its consumers."""

from __future__ import annotations

import ast

import pytest

import kicad_tooling.hwrepo.electrical as electrical_compatibility
from kicad_tooling.hwrepo.electrical_simulation_cases import (
    simulation_cases as canonical_projection,
)
from kicad_tooling.hwrepo.electrical_simulation_models import SimulationCase as canonical_case
from tests.lint_architecture_support import IMPLEMENTATION_MAX_LINES, REPO_ROOT, line_count

pytestmark = pytest.mark.architecture

OWNER = REPO_ROOT / "kicad_tooling/hwrepo/electrical_simulation_cases.py"
FACADE = REPO_ROOT / "kicad_tooling/hwrepo/electrical.py"
INTERNAL_CONSUMERS = (
    "kicad_tooling/ci_hosted_electrical_lane.py",
    "kicad_tooling/hwrepo/electrical_evidence.py",
    "kicad_tooling/hwrepo/electrical_runner.py",
    "kicad_tooling/hwrepo/electrical_charts.py",
    "kicad_tooling/hwrepo/project_source_access.py",
    "kicad_tooling/hwrepo/electrical_ac_comparison.py",
    "kicad_tooling/hwrepo/electrical_setup.py",
    "kicad_tooling/hwrepo/electrical_doctor.py",
)


def test_simulation_case_projection_has_one_owner_and_a_compatibility_export() -> None:
    owner_tree = ast.parse(OWNER.read_text(encoding="utf-8"), filename=str(OWNER))
    facade_tree = ast.parse(FACADE.read_text(encoding="utf-8"), filename=str(FACADE))
    owner_functions = {node.name for node in owner_tree.body if isinstance(node, ast.FunctionDef)}
    facade_definitions = {
        node.name
        for node in facade_tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    facade_exports = {
        alias.name
        for node in facade_tree.body
        if isinstance(node, ast.ImportFrom)
        and node.module is not None
        and node.module.endswith("electrical_simulation_cases")
        for alias in node.names
    }

    assert line_count(OWNER) < IMPLEMENTATION_MAX_LINES
    assert owner_functions == {"simulation_cases"}
    assert "simulation_cases" not in facade_definitions
    assert facade_exports == {"simulation_cases"}
    assert electrical_compatibility.simulation_cases is canonical_projection
    assert electrical_compatibility.SimulationCase is canonical_case


def test_internal_simulation_services_import_the_canonical_projection() -> None:
    for relative_path in INTERNAL_CONSUMERS:
        path = REPO_ROOT / relative_path
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        owner_imports = {
            alias.name
            for node in tree.body
            if isinstance(node, ast.ImportFrom)
            and node.module is not None
            and node.module.endswith("electrical_simulation_cases")
            for alias in node.names
        }
        compatibility_imports = {
            alias.name
            for node in tree.body
            if isinstance(node, ast.ImportFrom)
            and node.module is not None
            and node.module.endswith("electrical")
            for alias in node.names
        }

        assert "simulation_cases" in owner_imports, relative_path
        assert "simulation_cases" not in compatibility_imports, relative_path
