"""Guard the named immutable result contract for resistor-path services."""

from __future__ import annotations

import ast

import pytest

from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [
    pytest.mark.architecture,
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
]


def test_resistor_path_services_share_the_named_map_contract() -> None:
    owner = HWREPO / "resistor_paths.py"
    tree = ast.parse(owner.read_text(encoding="utf-8"), filename=owner.name)
    functions = {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)}

    assert line_count(owner) < IMPLEMENTATION_MAX_LINES
    assert {
        name: ast.unparse(function.returns)
        for name, function in functions.items()
        if name in {"visible_resistor_paths", "visible_resistor_pullups"}
        and function.returns is not None
    } == {
        "visible_resistor_paths": "VisibleResistorPathsByNet",
        "visible_resistor_pullups": "VisibleResistorPathsByNet",
    }

    family_index = functions["positive_power_net_families"]
    assert family_index.returns is not None
    assert ast.unparse(family_index.returns) == "PositivePowerNetFamiliesByNativeNet"


def _assert_pin_index_route(
    owner: str,
    function: ast.FunctionDef,
    index_name: str,
) -> None:
    path = HWREPO / owner
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    imports_index = any(
        isinstance(node, ast.ImportFrom)
        and node.level == 1
        and node.module == "netlist_pin_assignments"
        and any(alias.name == index_name for alias in node.names)
        for node in tree.body
    )
    calls_index = any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == index_name
        for node in ast.walk(function)
    )

    assert line_count(path) < IMPLEMENTATION_MAX_LINES
    assert imports_index
    assert calls_index


@pytest.mark.component_lint
def test_direct_resistor_paths_use_the_exact_pin_assignment_index() -> None:
    owner = HWREPO / "resistor_paths.py"
    tree = ast.parse(owner.read_text(encoding="utf-8"), filename=owner.name)
    direct_resistors = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "direct_resistors"
    )

    _assert_pin_index_route("resistor_paths.py", direct_resistors, "netlist_exact_pin_net_index")


@pytest.mark.interface_lint
@pytest.mark.power_lint
def test_resistor_array_evidence_uses_the_casefolded_pin_assignment_index() -> None:
    owner = HWREPO / "resistor_array_paths.py"
    tree = ast.parse(owner.read_text(encoding="utf-8"), filename=owner.name)
    evidence = next(
        node
        for node in tree.body
        if isinstance(node, ast.ClassDef) and node.name == "ResistorArrayNetlistEvidence"
    )
    pin_nets = next(
        node
        for node in evidence.body
        if isinstance(node, ast.AnnAssign)
        and isinstance(node.target, ast.Name)
        and node.target.id == "pin_nets"
    )
    factory = next(
        node
        for node in evidence.body
        if isinstance(node, ast.FunctionDef) and node.name == "from_netlist"
    )

    assert ast.unparse(pin_nets.annotation) == "NetlistPinNetIndex"
    _assert_pin_index_route("resistor_array_paths.py", factory, "netlist_pin_net_index")
