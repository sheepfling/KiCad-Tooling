"""Keep MOSFET pin assignment occurrences on their canonical owner."""

from __future__ import annotations

import ast

import pytest

from tests.lint_architecture_support import HWREPO

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.architecture]


_CONSUMERS = (
    ("design_lint_component_mosfet_terminals.py", "mosfets_with_drain_source_on_same_net"),
    ("design_lint_component_mosfet_terminals.py", "mosfets_with_gate_source_on_same_net"),
    ("design_lint_component_mosfet_terminals.py", "mosfets_with_gate_drain_on_same_net"),
)


def test_mosfet_scans_use_the_typed_occurrence_index() -> None:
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
        assignments = [
            node
            for node in ast.walk(function)
            if isinstance(node, ast.AnnAssign)
            and isinstance(node.target, ast.Name)
            and node.target.id == "nets_by_pin"
        ]
        assert len(assignments) == 1, function_name
        assignment = assignments[0]
        assert isinstance(assignment.annotation, ast.Name)
        assert assignment.annotation.id == "NetlistPinNetAssignmentsByPin"
        assert isinstance(assignment.value, ast.Call)
        assert isinstance(assignment.value.func, ast.Name)
        assert assignment.value.func.id == "netlist_pin_net_assignments"
        assert len(assignment.value.args) == 1
        assert isinstance(assignment.value.args[0], ast.Name)
        assert assignment.value.args[0].id == "observed"
        assert not any(
            isinstance(node, ast.Attribute)
            and node.attr == "nets"
            and isinstance(node.value, ast.Name)
            and node.value.id == "observed"
            for node in ast.walk(function)
        ), function_name
