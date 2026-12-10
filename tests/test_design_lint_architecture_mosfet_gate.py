"""Keep the MOSFET gate candidate focused and owned by the component theme."""

from __future__ import annotations

import ast
from types import MappingProxyType

import pytest

from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.architecture]

RULE_ID = "component.mosfet_gate_without_peer"
RULE_OWNERS = MappingProxyType(
    {
        "component.mosfet_gate_without_peer": (
            "kicad_tooling/hwrepo/mosfet_gate_connectivity.py#mosfet_gates_without_peer"
        ),
        "component.mosfet_gate_without_visible_source_bias": (
            "kicad_tooling/hwrepo/mosfet_gate_connectivity.py#mosfet_gates_without_visible_source_bias"
        ),
        "component.mosfet_gate_direct_drive": (
            "kicad_tooling/hwrepo/component_mosfet_gate_drive.py#mosfets_with_direct_output_gate_drive"
        ),
    }
)
_CONSUMERS = (
    ("mosfet_gate_connectivity.py", "mosfet_gates_without_peer"),
    ("mosfet_gate_connectivity.py", "mosfet_gates_without_visible_source_bias"),
    ("component_mosfet_gate_drive.py", "mosfets_with_direct_output_gate_drive"),
)


def test_mosfet_gate_predicate_has_a_small_theme_owned_module() -> None:
    source = HWREPO / "mosfet_gate_connectivity.py"
    direct_drive_source = HWREPO / "component_mosfet_gate_drive.py"
    pin_type_source = HWREPO / "component_pin_types.py"
    rules = {item.rule_id: item for item in rule_catalog().rules}

    assert source.is_file()
    assert line_count(source) < IMPLEMENTATION_MAX_LINES
    assert direct_drive_source.is_file()
    assert line_count(direct_drive_source) < IMPLEMENTATION_MAX_LINES
    assert pin_type_source.is_file()
    assert line_count(pin_type_source) < IMPLEMENTATION_MAX_LINES
    assert RULE_ID in RULE_OWNERS
    for rule_id, owner in RULE_OWNERS.items():
        rule = rules[rule_id]
        assert rule.theme == "components"
        assert rule.implementation_owner == owner
        assert owner in rule.implementation_refs
        assert "kicad_tooling/hwrepo/component_mosfet_symbols.py#mosfet_terminal_role" in (
            rule.implementation_refs
        )


def test_mosfet_gate_scans_use_the_canonical_pin_occurrence_projection() -> None:
    for filename, function_name in _CONSUMERS:
        tree = ast.parse((HWREPO / filename).read_text(encoding="utf-8"), filename=filename)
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
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "items"
            and isinstance(node.func.value, ast.Attribute)
            and node.func.value.attr == "nets"
            and isinstance(node.func.value.value, ast.Name)
            and node.func.value.value.id == "observed"
            for node in ast.walk(function)
        ), function_name
