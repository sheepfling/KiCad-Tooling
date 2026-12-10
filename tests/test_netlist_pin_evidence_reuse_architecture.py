"""Guard explicit source ownership for combined native pin evidence."""

from __future__ import annotations

import ast

import pytest

from tests.lint_architecture_support import HWREPO

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.architecture]


def _function(tree: ast.Module, name: str) -> ast.FunctionDef:
    return next(
        node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == name
    )


def _imports_pin_evidence_index(tree: ast.Module) -> bool:
    return any(
        isinstance(node, ast.ImportFrom)
        and node.level == 1
        and node.module == "netlist_pin_assignments"
        and "netlist_pin_evidence_index" in {alias.name for alias in node.names}
        for node in tree.body
    )


def _uses_index_attribute(function: ast.FunctionDef, target: str, attribute: str) -> bool:
    return any(
        isinstance(node, ast.Assign)
        and any(isinstance(item, ast.Name) and item.id == target for item in node.targets)
        and isinstance(node.value, ast.Attribute)
        and node.value.attr == attribute
        and isinstance(node.value.value, ast.Name)
        and node.value.value.id == "pin_evidence"
        for node in ast.walk(function)
    )


def test_control_input_checks_use_the_shared_typed_pin_evidence() -> None:
    path = HWREPO / "control_input_checks.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    function = _function(tree, "control_input_checks")

    assert _imports_pin_evidence_index(tree)
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "netlist_pin_evidence_index"
        for node in ast.walk(function)
    )
    assert _uses_index_attribute(function, "pin_nets", "net_assignments")
    assert _uses_index_attribute(function, "known_pins", "all_reported_pin_keys")
    assert _uses_index_attribute(function, "pin_types", "electrical_types_by_pin_key")
    assert not any(
        isinstance(node, ast.Attribute)
        and node.attr == "nets"
        and isinstance(node.value, ast.Name)
        and node.value.id == "observed"
        for node in ast.walk(function)
    )
