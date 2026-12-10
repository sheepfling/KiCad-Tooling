"""Keep midpoint-capacitor evidence on its source-aware netlist index."""

from __future__ import annotations

import ast

import pytest

from tests.lint_architecture_support import HWREPO

pytestmark = [pytest.mark.architecture, pytest.mark.evidence_lint]


def test_midpoint_capacitor_uses_one_typed_source_specific_pin_index() -> None:
    path = HWREPO / "can_termination_contract.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    function = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "_can_midpoint_capacitor_check"
    )
    imports_index = any(
        isinstance(node, ast.ImportFrom)
        and node.level == 1
        and node.module == "netlist_pin_assignments"
        and "netlist_pin_evidence_index" in {alias.name for alias in node.names}
        for node in tree.body
    )
    builds_index_once = (
        sum(
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "netlist_pin_evidence_index"
            for node in ast.walk(function)
        )
        == 1
    )
    reads_typed_sources = {
        node.attr
        for node in ast.walk(function)
        if isinstance(node, ast.Attribute)
        and isinstance(node.value, ast.Name)
        and node.value.id == "pin_evidence"
    }
    reads_raw_pin_sources = any(
        isinstance(node, ast.Attribute)
        and isinstance(node.value, ast.Name)
        and node.value.id == "observed"
        and node.attr in {"nets", "pin_functions", "pin_electrical_types"}
        for node in ast.walk(function)
    )

    assert imports_index
    assert builds_index_once
    assert {"function_or_net_assignment_pin_keys", "net_assignments"} <= reads_typed_sources
    assert not reads_raw_pin_sources
