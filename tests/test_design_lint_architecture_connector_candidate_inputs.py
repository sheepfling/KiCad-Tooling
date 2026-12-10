"""Guard connector candidate request ownership and compatibility imports."""

from __future__ import annotations

import ast

import pytest

from kicad_tooling.hwrepo import (
    design_lint_candidate_inputs,
    design_lint_connector_inputs,
)
from tests.lint_architecture_support import IMPLEMENTATION_MAX_LINES, REPO_ROOT, line_count

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.architecture]


def test_connector_candidate_inputs_live_in_the_connector_theme_owner() -> None:
    owner_path = REPO_ROOT / "kicad_tooling/hwrepo/design_lint_connector_inputs.py"
    owner_tree = ast.parse(owner_path.read_text(encoding="utf-8"))
    definitions = {node.name for node in owner_tree.body if isinstance(node, ast.ClassDef)}

    assert line_count(owner_path) < IMPLEMENTATION_MAX_LINES
    assert definitions >= {"ConnectorCandidateInputs", "ConnectorCandidateScanInputs"}


def test_internal_connector_route_imports_owner_and_legacy_group_reexports_it() -> None:
    owner = "design_lint_connector_inputs"
    for module_name in (
        "design_lint_candidate_inputs",
        "design_lint_connector_candidates",
        "design_lint_candidate_aggregation",
    ):
        path = REPO_ROOT / f"kicad_tooling/hwrepo/{module_name}.py"
        tree = ast.parse(path.read_text(encoding="utf-8"))
        assert any(
            isinstance(node, ast.ImportFrom)
            and node.module == owner
            and "ConnectorCandidateInputs" in {alias.name for alias in node.names}
            for node in tree.body
        ), module_name

    aggregation = ast.parse(
        (REPO_ROOT / "kicad_tooling/hwrepo/design_lint_candidate_aggregation.py").read_text(
            encoding="utf-8"
        )
    )
    assert any(
        isinstance(node, ast.ImportFrom)
        and node.module == owner
        and "ConnectorCandidateScanInputs" in {alias.name for alias in node.names}
        for node in aggregation.body
    )
    assert (
        design_lint_candidate_inputs.ConnectorCandidateInputs
        is design_lint_connector_inputs.ConnectorCandidateInputs
    )


def test_connector_scanner_owns_the_typed_scan_entrypoint() -> None:
    path = REPO_ROOT / "kicad_tooling/hwrepo/design_lint_connector_candidates.py"
    tree = ast.parse(path.read_text(encoding="utf-8"))
    functions = {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)}

    assert "scan_connector_candidate_scan" in functions
    assert "scan_connector_candidate_inputs" in functions
    assert (
        ast.unparse(functions["scan_connector_candidate_scan"].args)
        == "request: ConnectorCandidateScanInputs"
    )
