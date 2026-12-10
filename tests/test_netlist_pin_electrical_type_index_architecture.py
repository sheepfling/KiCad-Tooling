"""Keep peer-reference checks on the canonical electrical-type view."""

from __future__ import annotations

import ast

import pytest

from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [pytest.mark.architecture, pytest.mark.design_lint, pytest.mark.interface_lint]

_INDEX_CONSUMERS = (
    ("peer_reference_assignments.py", "peer_reference_assignments"),
    ("can_peer_reference_scan.py", "scan_can_peer_references"),
    ("i2c_peer_reference_scan.py", "scan_i2c_peer_references"),
    ("serial_peer_reference_domains.py", "pin_index"),
    ("spi_peer_reference_scan.py", "scan_spi_peer_references"),
)
_EVIDENCE_PASS_THROUGH_CONSUMERS = (
    ("can_peer_reference_scan.py", "scan_can_peer_references"),
    ("i2c_peer_reference_scan.py", "scan_i2c_peer_references"),
    ("serial_peer_reference_domains.py", "reference_domain"),
    ("spi_peer_reference_scan.py", "scan_spi_peer_references"),
)
_PROTOCOL_TYPE_INDEX_CONSUMERS = (
    ("can_tx_rx_same_net.py", "can_tx_rx_same_net_candidates"),
    ("i2c_same_net.py", "i2c_sda_scl_same_net_candidates"),
    ("i3c_same_net.py", "i3c_sda_scl_same_net_candidates"),
    ("rs485_ab_same_net.py", "rs485_ab_same_net_candidates"),
    ("rs485_same_net.py", "rs485_data_input_output_same_net_candidates"),
    ("serial_endpoint_role_collision.py", "serial_endpoint_role_collision_candidates"),
    ("signal_pair_tx_output_sharing.py", "tx_output_sharing_groups"),
    ("spi_role_assignments.py", "spi_role_assignment_groups"),
    ("usb_c_cc_controller_same_net.py", "usb_c_cc_controller_same_net_candidates"),
    ("usb_c_sbu_pair_analysis.py", "usb_c_sbu_role_pairs"),
    ("usb_data_same_net.py", "usb_data_same_net_candidates"),
)
_NATIVE_TYPE_INDEX_CONSUMERS = (
    ("connector_footprint_peer_pins.py", "scan_connector_footprint_peer_pin_assignments"),
    (
        "connector_footprint_peer_metadata.py",
        "connector_footprint_peer_pin_metadata_assignment_divergences",
    ),
    (
        "connector_footprint_peer_metadata_open.py",
        "connector_footprint_peer_pin_metadata_open_outliers",
    ),
    (
        "connector_footprint_peer_missing_metadata.py",
        "connector_footprint_peer_pin_missing_metadata_assignment_divergences",
    ),
    (
        "connector_footprint_peer_missing_metadata_open.py",
        "connector_footprint_peer_pin_missing_metadata_open_outliers",
    ),
    (
        "connector_footprint_peer_missing_metadata_all_open.py",
        "connector_footprint_peer_pin_missing_metadata_all_open",
    ),
)


def _function(tree: ast.Module, name: str) -> ast.FunctionDef:
    return next(
        node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == name
    )


def test_peer_reference_services_share_the_typed_electrical_type_view() -> None:
    for module_name, function_name in _INDEX_CONSUMERS:
        path = HWREPO / module_name
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=module_name)
        function = _function(tree, function_name)
        imports_owner = any(
            isinstance(node, ast.ImportFrom)
            and node.level == 1
            and node.module == "netlist_pin_assignments"
            and any(alias.name == "netlist_pin_electrical_type_index" for alias in node.names)
            for node in tree.body
        )
        calls_owner = sum(
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "netlist_pin_electrical_type_index"
            for node in ast.walk(function)
        )

        assert line_count(path) < IMPLEMENTATION_MAX_LINES
        assert imports_owner, module_name
        assert calls_owner == 1, module_name


def test_protocol_same_net_services_use_the_shared_electrical_type_index() -> None:
    for module_name, function_name in _PROTOCOL_TYPE_INDEX_CONSUMERS:
        path = HWREPO / module_name
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=module_name)
        function = _function(tree, function_name)
        imports_owner = any(
            isinstance(node, ast.ImportFrom)
            and node.level == 1
            and node.module == "netlist_pin_assignments"
            and any(alias.name == "netlist_pin_electrical_type_index" for alias in node.names)
            for node in tree.body
        )
        calls_owner = sum(
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "netlist_pin_electrical_type_index"
            for node in ast.walk(function)
        )
        direct_maps = [
            node
            for node in ast.walk(function)
            if isinstance(node, ast.DictComp)
            and any(
                isinstance(generator.iter, ast.Call)
                and isinstance(generator.iter.func, ast.Attribute)
                and generator.iter.func.attr == "items"
                and isinstance(generator.iter.func.value, ast.Attribute)
                and generator.iter.func.value.attr == "pin_electrical_types"
                for generator in node.generators
            )
        ]

        assert line_count(path) < IMPLEMENTATION_MAX_LINES
        assert imports_owner, module_name
        assert calls_owner == 1, module_name
        assert not direct_maps, module_name


def test_peer_scans_pass_one_electrical_type_view_to_return_pin_evidence() -> None:
    for module_name, function_name in _EVIDENCE_PASS_THROUGH_CONSUMERS:
        tree = ast.parse((HWREPO / module_name).read_text(encoding="utf-8"))
        calls = [
            node
            for node in ast.walk(_function(tree, function_name))
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "peer_reference_assignments"
        ]

        assert len(calls) == 1, module_name
        assert any(keyword.arg == "electrical_types_by_pin_key" for keyword in calls[0].keywords), (
            module_name
        )


def test_evidence_index_and_serial_snapshot_use_the_shared_contract() -> None:
    owner = HWREPO / "netlist_pin_assignments.py"
    owner_tree = ast.parse(owner.read_text(encoding="utf-8"), filename=owner.name)
    evidence_builder = _function(owner_tree, "netlist_pin_evidence_index")
    builder_calls = [
        node
        for node in ast.walk(evidence_builder)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "netlist_pin_electrical_type_index"
    ]

    serial_types = HWREPO / "serial_peer_reference_types.py"
    serial_tree = ast.parse(serial_types.read_text(encoding="utf-8"), filename=serial_types.name)
    index_class = next(
        node
        for node in serial_tree.body
        if isinstance(node, ast.ClassDef) and node.name == "SerialPeerPinIndex"
    )
    field = next(
        node
        for node in index_class.body
        if isinstance(node, ast.AnnAssign)
        and isinstance(node.target, ast.Name)
        and node.target.id == "electrical_types_by_pin_key"
    )

    assert len(builder_calls) == 1
    assert isinstance(field.annotation, ast.Name)
    assert field.annotation.id == "NetlistPinElectricalTypeIndex"


def test_connector_metadata_scans_select_the_exact_native_type_view() -> None:
    for module_name, function_name in _NATIVE_TYPE_INDEX_CONSUMERS:
        path = HWREPO / module_name
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=module_name)
        function = _function(tree, function_name)
        imports_owner = any(
            isinstance(node, ast.ImportFrom)
            and node.level == 1
            and node.module == "netlist_pin_assignments"
            and any(
                alias.name == "netlist_pin_native_electrical_type_index" for alias in node.names
            )
            for node in tree.body
        )
        owner_calls = sum(
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "netlist_pin_native_electrical_type_index"
            for node in ast.walk(function)
        )
        direct_maps = [
            node
            for node in ast.walk(function)
            if isinstance(node, ast.DictComp)
            and any(
                isinstance(generator.iter, ast.Call)
                and isinstance(generator.iter.func, ast.Attribute)
                and generator.iter.func.attr == "items"
                and isinstance(generator.iter.func.value, ast.Attribute)
                and generator.iter.func.value.attr == "pin_electrical_types"
                for generator in node.generators
            )
        ]

        assert line_count(path) < IMPLEMENTATION_MAX_LINES
        assert imports_owner, module_name
        assert owner_calls == 1, module_name
        assert not direct_maps, module_name
