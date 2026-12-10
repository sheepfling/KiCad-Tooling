"""Guard authored membership against rebuilding native pin assignments."""

from __future__ import annotations

import ast

import pytest

from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = pytest.mark.architecture


def test_net_pin_membership_uses_the_shared_casefolded_pin_index() -> None:
    path = HWREPO / "netlist_membership.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    function = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "net_pin_membership"
    )
    imports_index = any(
        isinstance(node, ast.ImportFrom)
        and node.level == 1
        and node.module == "netlist_pin_assignments"
        and any(alias.name == "netlist_pin_net_index" for alias in node.names)
        for node in tree.body
    )
    calls_index = any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "netlist_pin_net_index"
        for node in ast.walk(function)
    )
    rebuilds_assignments = any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "items"
        and isinstance(node.func.value, ast.Attribute)
        and node.func.value.attr == "nets"
        for node in ast.walk(function)
    )

    assert line_count(path) < IMPLEMENTATION_MAX_LINES
    assert imports_index
    assert calls_index
    assert not rebuilds_assignments
