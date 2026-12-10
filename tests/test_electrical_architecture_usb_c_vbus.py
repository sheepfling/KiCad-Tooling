"""Keep USB-C VBUS checks on the canonical native pin assignment index."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

pytestmark = pytest.mark.architecture

REPOSITORY_ROOT = Path(__file__).parents[1]
VBUS_SOURCE = REPOSITORY_ROOT / "kicad_tooling/hwrepo/usb_c_vbus.py"


def _function(tree: ast.Module, name: str) -> ast.FunctionDef:
    return next(
        node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == name
    )


def test_vbus_checks_use_the_shared_typed_pin_net_index() -> None:
    source = VBUS_SOURCE.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(VBUS_SOURCE))
    imports = {
        alias.name
        for node in tree.body
        if isinstance(node, ast.ImportFrom) and node.module == "netlist_pin_assignments"
        for alias in node.names
    }

    assert len(source.splitlines()) < 500
    assert {"NetlistPinNetIndex", "netlist_pin_net_index"} <= imports
    for name in ("usb_c_vbus_path_check", "usb_c_vbus_capacitance_check"):
        function = _function(tree, name)
        indexes = [
            node
            for node in ast.walk(function)
            if isinstance(node, ast.AnnAssign)
            and isinstance(node.target, ast.Name)
            and node.target.id == "pin_nets"
        ]

        assert len(indexes) == 1
        index = indexes[0]
        assert isinstance(index.annotation, ast.Name)
        assert index.annotation.id == "NetlistPinNetIndex"
        assert isinstance(index.value, ast.Call)
        assert isinstance(index.value.func, ast.Name)
        assert index.value.func.id == "netlist_pin_net_index"
        assert len(index.value.args) == 1
        assert isinstance(index.value.args[0], ast.Name)
        assert index.value.args[0].id == "observed"
        assert not any(
            isinstance(node, ast.Attribute)
            and node.attr == "nets"
            and isinstance(node.value, ast.Name)
            and node.value.id == "observed"
            for node in ast.walk(function)
        )
