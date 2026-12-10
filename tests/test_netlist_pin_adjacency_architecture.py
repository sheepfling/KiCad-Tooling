"""Guard the shared bidirectional netlist assignment route."""

from __future__ import annotations

import ast

import pytest

from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.evidence_lint,
    pytest.mark.interface_lint,
    pytest.mark.architecture,
]


def _function(tree: ast.Module, name: str) -> ast.FunctionDef:
    return next(
        node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == name
    )


def _class(tree: ast.Module, name: str) -> ast.ClassDef:
    return next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == name)


def _calls(function: ast.FunctionDef, name: str) -> int:
    return sum(
        isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == name
        for node in ast.walk(function)
    )


def _reads_native_net_items(function: ast.FunctionDef) -> bool:
    return any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "items"
        and isinstance(node.func.value, ast.Attribute)
        and node.func.value.attr == "nets"
        and isinstance(node.func.value.value, ast.Name)
        and node.func.value.value.id == "observed"
        for node in ast.walk(function)
    )


def test_canonical_adjacency_owner_builds_both_directions_from_one_netlist_walk() -> None:
    path = HWREPO / "netlist_pin_assignments.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    builder = _function(tree, "netlist_pin_adjacency_index")
    native_net_walks = [
        node
        for node in ast.walk(builder)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "items"
        and isinstance(node.func.value, ast.Attribute)
        and node.func.value.attr == "nets"
        and isinstance(node.func.value.value, ast.Name)
        and node.func.value.value.id == "observed"
    ]

    assert line_count(path) < IMPLEMENTATION_MAX_LINES
    assert len(native_net_walks) == 1
    assert any(
        isinstance(node, ast.Name) and node.id == "NetlistPinAdjacencyIndex"
        for node in ast.walk(builder)
    )
    assert {
        keyword.arg
        for node in ast.walk(builder)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "NetlistPinAdjacencyIndex"
        for keyword in node.keywords
    } == {"nets_by_pin_key", "pin_keys_by_net_key"}


def test_usb_peer_adapter_uses_canonical_adjacency_without_rebuilding_maps() -> None:
    endpoint_path = HWREPO / "usb_peer_endpoint_analysis.py"
    endpoint_tree = ast.parse(
        endpoint_path.read_text(encoding="utf-8"), filename=endpoint_path.name
    )
    builder = _function(endpoint_tree, "pin_net_index")
    assert line_count(endpoint_path) < IMPLEMENTATION_MAX_LINES
    assert _calls(builder, "netlist_pin_adjacency_index") == 1
    assert not _reads_native_net_items(builder)

    types_path = HWREPO / "usb_peer_reference_types.py"
    types_tree = ast.parse(types_path.read_text(encoding="utf-8"), filename=types_path.name)
    wrapper = _class(types_tree, "UsbPeerPinNetIndex")
    adjacency = next(node for node in wrapper.body if isinstance(node, ast.AnnAssign))
    assert isinstance(adjacency.target, ast.Name) and adjacency.target.id == "adjacency"
    assert adjacency.annotation is not None and any(
        isinstance(node, ast.Name) and node.id == "NetlistPinAdjacencyIndex"
        for node in ast.walk(adjacency.annotation)
    )


def test_ethernet_management_uses_the_shared_bidirectional_projection() -> None:
    path = HWREPO / "bus_ethernet_pair_labels.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    data = _function(tree, "ethernet_data_label_mismatch_candidates")
    management = _function(tree, "ethernet_management_label_mismatch_candidates")

    assert line_count(path) < IMPLEMENTATION_MAX_LINES
    assert _calls(data, "netlist_exact_pin_net_index") == 1
    assert not _reads_native_net_items(data)
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "get"
        and isinstance(node.func.value, ast.Attribute)
        and node.func.value.attr == "nets"
        and isinstance(node.func.value.value, ast.Name)
        and node.func.value.value.id == "observed"
        for node in ast.walk(data)
    )
    assert _calls(management, "netlist_pin_adjacency_index") == 1
    assert not _calls(management, "netlist_pin_net_index")
    assert not _calls(management, "netlist_casefolded_net_pin_index")
    assert not _reads_native_net_items(management)
