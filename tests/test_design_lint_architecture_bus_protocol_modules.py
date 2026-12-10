"""Keep protocol lint implementations small and theme-owned."""

from __future__ import annotations

import ast

import pytest

from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.architecture,
]

BUS_ANALYSIS_MODULES = (
    "bus_signal_roles.py",
    "i3c_signal_named_rail.py",
    "i3c_same_net.py",
    "i3c_unconnected_pins.py",
    "i3c_generic_connector_candidates.py",
    "i3c_generic_connector_models.py",
    "design_lint_i3c_generic_connector_candidate_evidence.py",
    "design_lint_i3c_generic_connector_candidates.py",
    "two_wire_generic_connector_models.py",
    "two_wire_generic_connector_candidates.py",
    "usb_data_same_net.py",
    "design_lint_two_wire_signal_candidates.py",
    "design_lint_serial_signal_candidates.py",
    "design_lint_spi_signal_candidates.py",
    "i2c_unconnected_pins.py",
    "can_unconnected_direction_pins.py",
    "bus_signal_pairs.py",
    "can_line_polarity.py",
    "bus_ethernet_pair_labels.py",
    "design_lint_ethernet_candidates.py",
    "ethernet_generic_connector_candidates.py",
    "ethernet_generic_connector_models.py",
    "design_lint_ethernet_generic_connector_candidate_evidence.py",
    "design_lint_ethernet_generic_connector_candidates.py",
    "rs485_data_label_mismatch.py",
    "can_tx_rx_label_mismatch.py",
    "design_lint_can_tx_rx_label_candidate_evidence.py",
    "can_tx_rx_same_net.py",
    "design_lint_rs485_candidates.py",
    "rs485_data_functions.py",
    "rs485_signal_named_rail.py",
    "rs485_same_net.py",
    "rs485_ab_same_net.py",
    "rs485_line_label_mismatch.py",
    "rs485_unconnected_data_pins.py",
    "rs485_unconnected_line_pin.py",
    "rs485_unconnected_pin_inventory.py",
    "design_lint_rs485_unconnected_candidate_evidence.py",
    "design_lint_interfaces_usb_data_polarity.py",
    "usb_unconnected_data.py",
    "spi_unconnected_data_pins.py",
    "spi_unconnected_clock_pin.py",
    "serial_unconnected_pins.py",
    "i2c_signal_label.py",
    "i2c_same_net.py",
    "serial_same_net.py",
    "serial_endpoint_role_collision.py",
    "design_lint_serial_endpoint_role_candidate_evidence.py",
    "design_lint_usb_c_sbu_same_net_candidate_evidence.py",
    "design_lint_usb_c_sbu_unconnected_pin_candidate_evidence.py",
    "usb_c_sbu_pair_analysis.py",
    "serial_tx_rx_label_mismatch.py",
    "serial_signal_named_rail.py",
    "named_rail_pin_evidence.py",
    "serial_tx_output_sharing.py",
    "spi_data_label.py",
    "spi_clock_select_label_mismatch.py",
    "design_lint_spi_clock_select_label_candidate_evidence.py",
    "spi_signal_named_rail.py",
    "can_signal_named_rail.py",
    "bus_ethernet_signal_named_rail.py",
    "bus_ethernet_management_named_rail.py",
    "spi_same_net.py",
    "spi_clock_data_same_net.py",
    "spi_control_same_net.py",
    "spi_role_assignments.py",
    "spi_shared_chip_select.py",
    "design_lint_spi_shared_chip_select_candidate_evidence.py",
    "spi_shared_data_outputs.py",
    "resistor_paths.py",
    "resistor_array_paths.py",
    "peer_reference_assignments.py",
    "i2c_pullup_contract_paths.py",
    "i2c_pullup_contract.py",
    "i2c_pullup_capacitance.py",
    "i2c_pullup_voltage_coverage.py",
    "i2c_pullup_heuristics.py",
    "can_termination_contract.py",
    "can_termination_heuristics.py",
    "can_peer_heuristics.py",
    "usb_c_vbus.py",
    "usb_c_cc_same_net.py",
    "usb_c_contract.py",
    "spi_bias_heuristics.py",
    "spi_contract.py",
)


def test_bus_protocol_implementation_modules_stay_below_review_limit() -> None:
    modules = [HWREPO / name for name in BUS_ANALYSIS_MODULES]
    module_sizes = {path.name: line_count(path) for path in modules}
    oversized = {
        name: lines for name, lines in module_sizes.items() if lines >= IMPLEMENTATION_MAX_LINES
    }

    assert not oversized, (
        "Split bus-protocol modules at the 500-line review threshold; "
        f"oversized modules: {oversized}"
    )


def test_protocol_scans_use_the_shared_pin_net_index() -> None:
    scanners = {
        "can_generic_connector_candidates.py": "generic_can_connector_pairs",
        "can_tx_rx_label_mismatch.py": "can_tx_rx_label_mismatch_candidates",
        "serial_generic_connector_candidates.py": "serial_generic_connector_pairs",
        "serial_tx_rx_label_mismatch.py": "serial_tx_rx_label_mismatch_candidates",
        "spi_generic_connector_candidates.py": "generic_spi_connector_triads",
        "rs485_generic_connector_candidates.py": "rs485_generic_connector_pairs",
        "ethernet_generic_connector_candidates.py": "generic_ethernet_connector_pairs",
    }
    for filename, function_name in scanners.items():
        source = (HWREPO / filename).read_text(encoding="utf-8")
        tree = ast.parse(source)
        assert any(
            isinstance(node, ast.ImportFrom)
            and node.module == "netlist_pin_assignments"
            and "netlist_pin_net_index" in {alias.name for alias in node.names}
            for node in tree.body
        ), filename
        function = next(
            node
            for node in tree.body
            if isinstance(node, ast.FunctionDef) and node.name == function_name
        )
        assert any(
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "netlist_pin_net_index"
            and len(node.args) == 1
            and isinstance(node.args[0], ast.Name)
            and node.args[0].id == "observed"
            for node in ast.walk(function)
        ), filename


def test_two_wire_connector_protocol_owners_use_the_shared_indexed_scan() -> None:
    for filename, function_name in (
        ("i2c_generic_connector_candidates.py", "generic_i2c_connector_pairs"),
        ("i3c_generic_connector_candidates.py", "generic_i3c_connector_pairs"),
    ):
        source = (HWREPO / filename).read_text(encoding="utf-8")
        tree = ast.parse(source)
        function = next(
            node
            for node in tree.body
            if isinstance(node, ast.FunctionDef) and node.name == function_name
        )
        assert any(
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "generic_two_wire_connector_pairs"
            for node in ast.walk(function)
        ), filename

    shared = HWREPO / "two_wire_generic_connector_candidates.py"
    tree = ast.parse(shared.read_text(encoding="utf-8"))
    function = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "generic_two_wire_connector_pairs"
    )
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "netlist_pin_net_index"
        and len(node.args) == 1
        and isinstance(node.args[0], ast.Name)
        and node.args[0].id == "observed"
        for node in ast.walk(function)
    )
    assert not any(
        isinstance(node, ast.For)
        and isinstance(node.iter, ast.Call)
        and isinstance(node.iter.func, ast.Attribute)
        and node.iter.func.attr == "items"
        and isinstance(node.iter.func.value, ast.Attribute)
        and node.iter.func.value.attr == "nets"
        for node in ast.walk(function)
    ), shared.name


def test_label_and_bias_scans_use_the_matching_shared_pin_identity_index() -> None:
    scanners = {
        "i2c_signal_label.py": (
            "i2c_signal_label_role_candidates",
            "netlist_exact_pin_net_index",
        ),
        "bus_ethernet_pair_labels.py": (
            "ethernet_data_label_mismatch_candidates",
            "netlist_exact_pin_net_index",
        ),
        "bus_ethernet_pair_labels.py:management": (
            "ethernet_management_label_mismatch_candidates",
            "netlist_pin_adjacency_index",
        ),
        "spi_bias_heuristics.py": (
            "spi_active_low_chip_selects_without_pullups",
            "netlist_exact_pin_net_index",
        ),
    }
    for scanner, (function_name, index_name) in scanners.items():
        filename = scanner.partition(":")[0]
        tree = ast.parse((HWREPO / filename).read_text(encoding="utf-8"), filename=filename)
        assert any(
            isinstance(node, ast.ImportFrom)
            and node.module == "netlist_pin_assignments"
            and index_name in {alias.name for alias in node.names}
            for node in tree.body
        ), scanner
        function = next(
            node
            for node in tree.body
            if isinstance(node, ast.FunctionDef) and node.name == function_name
        )
        assert any(
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == index_name
            and len(node.args) == 1
            and isinstance(node.args[0], ast.Name)
            and node.args[0].id == "observed"
            for node in ast.walk(function)
        ), scanner
