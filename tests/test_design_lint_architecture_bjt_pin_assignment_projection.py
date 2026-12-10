"""Keep BJT pin-to-net occurrence projections on their canonical owner."""

from __future__ import annotations

import ast

import pytest

from tests.lint_architecture_support import HWREPO

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.architecture]


_CONSUMERS = (
    ("component_bjt_base_drive.py", "bjts_with_direct_output_base_drive"),
    ("component_bjt_base_bias.py", "bjts_without_visible_emitter_bias"),
    ("design_lint_component_bjt_terminals.py", "_fitted_bjt_role_mappings"),
)


def test_bjt_scans_use_the_typed_occurrence_index() -> None:
    for filename, function_name in _CONSUMERS:
        route = HWREPO / filename
        tree = ast.parse(route.read_text(encoding="utf-8"), filename=filename)
        imported_names = {
            alias.name
            for node in tree.body
            if isinstance(node, ast.ImportFrom) and node.module == "netlist_pin_assignments"
            for alias in node.names
        }
        assert {
            "NetlistPinNetAssignmentsByPin",
            "netlist_pin_net_assignments",
        } <= imported_names, filename

        functions = {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)}
        function = functions[function_name]
        assignment = next(
            node
            for node in ast.walk(function)
            if isinstance(node, ast.AnnAssign)
            and isinstance(node.target, ast.Name)
            and node.target.id == "nets_by_pin"
        )
        assert isinstance(assignment.annotation, ast.Name)
        assert assignment.annotation.id == "NetlistPinNetAssignmentsByPin"
        assert isinstance(assignment.value, ast.Call)
        assert isinstance(assignment.value.func, ast.Name)
        assert assignment.value.func.id == "netlist_pin_net_assignments"
        assert len(assignment.value.args) == 1
        assert isinstance(assignment.value.args[0], ast.Name)
        assert assignment.value.args[0].id == "observed"
