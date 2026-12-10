"""Guard canonical source indexes used by mapped reference bonds."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [pytest.mark.architecture, pytest.mark.design_lint, pytest.mark.interface_lint]


def test_reference_bond_review_uses_shared_casefold_and_pin_net_indexes() -> None:
    owner = HWREPO / "reference_bonds.py"
    behavior_suite = Path(__file__).resolve().with_name("test_serial_peer_reference_maps.py")
    tree = ast.parse(owner.read_text(encoding="utf-8"), filename=owner.name)
    function = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "reference_bond_issues"
    )

    assert line_count(owner) < IMPLEMENTATION_MAX_LINES
    assert line_count(behavior_suite) < IMPLEMENTATION_MAX_LINES
    assert line_count(Path(__file__)) < IMPLEMENTATION_MAX_LINES

    imported = {
        node.module: {alias.name for alias in node.names}
        for node in tree.body
        if isinstance(node, ast.ImportFrom) and node.level == 1 and node.module is not None
    }
    assert {
        "casefolded_unique_index",
        "lookup_unique_casefold",
    } <= imported["casefold_mapping_lookup"]
    assert {
        "netlist_pin_net_index",
        "netlist_pin_nets_sorted",
    } <= imported["netlist_pin_assignments"]
    assert not any(
        isinstance(node, ast.FunctionDef) and node.name == "_lookup" for node in tree.body
    )

    called_names = [
        node.func.id
        for node in ast.walk(function)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    ]
    assert called_names.count("lookup_unique_casefold") == 3
    assert called_names.count("casefolded_unique_index") == 1
    assert called_names.count("netlist_pin_net_index") == 1
    assert called_names.count("netlist_pin_nets_sorted") == 1
    assert not any(
        isinstance(node, ast.Attribute)
        and isinstance(node.value, ast.Name)
        and node.value.id == "observed"
        and node.attr == "nets"
        for node in ast.walk(function)
    )
