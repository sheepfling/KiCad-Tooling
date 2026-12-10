"""Guard small bus and peer-candidate dispatch coordinators."""

from __future__ import annotations

import ast
import inspect

import pytest

from kicad_tooling.hwrepo import (
    design_lint_candidate_aggregation,
    design_lint_peer_candidates,
    design_lint_peer_scan,
    digital_peer_voltage_types,
)
from kicad_tooling.hwrepo.connector_pin_metadata import connector_pin_metadata_matches_inventory
from kicad_tooling.hwrepo.design_lint_candidate_inputs import DesignLintCandidateInputs
from tests.lint_architecture_support import (
    FACADE_MAX_LINES,
    HWREPO,
    IMPLEMENTATION_MAX_LINES,
    line_count,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.architecture,
]


def test_peer_candidate_coordinator_delegates_by_protocol() -> None:
    facade = HWREPO / "design_lint_peer_scan.py"
    compatibility = HWREPO / "design_lint_peer_candidates.py"
    modules = (
        "design_lint_serial_peer_candidates.py",
        "design_lint_usb_peer_candidates.py",
        "design_lint_usb_peer_group_candidates.py",
        "design_lint_spi_peer_candidates.py",
        "design_lint_digital_peer_voltage_candidates.py",
        "design_lint_usb_c_candidates.py",
    )

    assert line_count(facade) < FACADE_MAX_LINES
    assert line_count(compatibility) < FACADE_MAX_LINES
    assert all((HWREPO / name).is_file() for name in modules)

    tree = ast.parse(facade.read_text(encoding="utf-8"), filename=facade.name)
    calls = {
        node.func.id
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    }
    candidate_constructions = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "Candidate"
    ]

    assert {
        "serial_unmapped_peer_candidates",
        "serial_reference_candidates",
        "spi_participant_candidates",
        "digital_peer_voltage_candidates",
        "usb_peer_group_candidates",
        "usb_c_peer_candidates",
    } <= calls
    assert not candidate_constructions, "Peer dispatch should not construct lint findings."
    assert (
        design_lint_peer_candidates.scan_peer_candidates
        is design_lint_peer_scan.scan_peer_candidates
    )
    assert (
        design_lint_peer_candidates.DigitalPeerVoltageLintContext
        is digital_peer_voltage_types.DigitalPeerVoltageLintContext
    )


def test_bus_candidate_coordinator_delegates_by_theme_in_stable_order() -> None:
    coordinator = HWREPO / "design_lint_bus_candidates.py"
    modules = (
        "design_lint_i2c_candidates.py",
        "design_lint_i2c_bus_candidates.py",
        "design_lint_i2c_pullup_candidates.py",
        "design_lint_spi_candidates.py",
        "design_lint_spi_bus_candidates.py",
        "design_lint_spi_generic_connector_candidates.py",
        "design_lint_serial_bus_candidates.py",
        "design_lint_serial_generic_connector_candidates.py",
        "design_lint_unconnected_interface_candidates.py",
        "design_lint_can_candidates.py",
        "design_lint_rs485_candidates.py",
        "design_lint_debug_connector_candidates.py",
        "design_lint_ethernet_candidates.py",
        "design_lint_signal_pair_candidates.py",
        "design_lint_interfaces_usb_data_polarity.py",
        "design_lint_two_wire_signal_candidates.py",
        "design_lint_bus_named_rail_candidates.py",
        "design_lint_serial_signal_candidates.py",
        "design_lint_spi_signal_candidates.py",
        "design_lint_bus_named_rail_candidates.py",
    )

    assert line_count(coordinator) < IMPLEMENTATION_MAX_LINES
    assert all((HWREPO / name).is_file() for name in modules)
    grouped_candidates = tuple(
        HWREPO / name
        for name in (
            "design_lint_two_wire_signal_candidates.py",
            "design_lint_serial_signal_candidates.py",
            "design_lint_spi_signal_candidates.py",
        )
    )
    assert all(line_count(path) < IMPLEMENTATION_MAX_LINES for path in grouped_candidates)

    tree = ast.parse(coordinator.read_text(encoding="utf-8"), filename=coordinator.name)
    function = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "scan_bus_candidates"
    )
    candidate_assignments = [
        node
        for node in function.body
        if isinstance(node, ast.Assign)
        and any(
            isinstance(target, ast.Name) and target.id == "candidates" for target in node.targets
        )
    ]
    assert len(candidate_assignments) == 1
    candidate_tuple = candidate_assignments[0].value
    assert isinstance(candidate_tuple, ast.Tuple)
    candidate_group_order = []
    for item in candidate_tuple.elts:
        value = item.value if isinstance(item, ast.Starred) else item
        if isinstance(value, ast.Attribute) and value.attr == "candidates":
            assert isinstance(value.value, ast.Name)
            candidate_group_order.append(value.value.id)
        elif isinstance(value, ast.Name):
            candidate_group_order.append(value.id)
        else:
            assert isinstance(value, ast.Call) and isinstance(value.func, ast.Name)
            candidate_group_order.append(value.func.id)
    typed_theme_scans = [
        node.func.id
        for node in sorted(
            (node for node in ast.walk(function) if isinstance(node, ast.Call)),
            key=lambda node: node.lineno,
        )
        if isinstance(node.func, ast.Name)
        and node.func.id
        in {
            "scan_i2c_protocol_bus_candidates",
            "scan_spi_protocol_bus_candidates",
            "scan_can_candidates",
            "scan_rs485_candidates",
        }
    ]
    candidate_constructions = [
        node
        for node in ast.walk(function)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "Candidate"
    ]

    assert typed_theme_scans == [
        "scan_i2c_protocol_bus_candidates",
        "scan_spi_protocol_bus_candidates",
        "scan_can_candidates",
        "scan_rs485_candidates",
    ]
    assert candidate_group_order == [
        "i2c_result",
        "two_wire_candidates",
        "serial_candidates",
        "debug_connector_candidates",
        "spi_result",
        "unconnected_interface_candidates_result",
        "can_result",
        "rs485_result",
        "ethernet_candidate_items",
        "named_rail_candidates",
        "complementary_candidates",
        "usb_data_polarity_candidates",
        "usb_lane_candidates",
        "usb_data_candidates",
        "usb_c_same_net_candidates_result",
        "crossed_cc_candidates",
        "sbu_candidates",
        "differential_pair_candidates",
        "i2c_address_candidates",
    ]
    assert not candidate_constructions, "Bus dispatch should not construct lint findings."

    named_rail_tree = ast.parse(
        (HWREPO / "design_lint_bus_named_rail_candidates.py").read_text(encoding="utf-8")
    )
    named_rail_function = next(
        node
        for node in named_rail_tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "bus_named_rail_candidates"
    )
    named_rail_calls = sorted(
        (node.lineno, node.func.id)
        for node in ast.walk(named_rail_function)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    )
    assert [name for _, name in named_rail_calls] == [
        "ethernet_management_signal_on_named_rail_candidates",
        "ethernet_signal_on_named_rail_candidates",
        "usb_signal_on_named_rail_candidates",
        "usb_c_cc_signal_on_named_rail_candidates",
        "usb_c_sbu_signal_on_named_rail_candidates",
    ]


def test_generic_connector_protocols_share_pin_metadata_inventory_check() -> None:
    helper = HWREPO / "connector_pin_metadata.py"
    modules = (
        "can_generic_connector_candidates.py",
        "spi_generic_connector_candidates.py",
        "serial_generic_connector_candidates.py",
        "two_wire_generic_connector_candidates.py",
    )
    assert line_count(helper) < IMPLEMENTATION_MAX_LINES
    for name in modules:
        source = HWREPO / name
        tree = ast.parse(source.read_text(encoding="utf-8"), filename=source.name)
        imports = {
            (node.module, alias.name)
            for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom)
            for alias in node.names
        }
        local_helpers = {node.name for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)}
        assert ("connector_pin_metadata", "connector_pin_metadata_matches_inventory") in imports
        assert "_metadata_matches_inventory" not in local_helpers

    i2c_facade = HWREPO / "i2c_generic_connector_candidates.py"
    i2c_tree = ast.parse(i2c_facade.read_text(encoding="utf-8"), filename=i2c_facade.name)
    i2c_imports = {
        (node.module, alias.name)
        for node in ast.walk(i2c_tree)
        if isinstance(node, ast.ImportFrom)
        for alias in node.names
    }
    assert (
        "two_wire_generic_connector_candidates",
        "generic_two_wire_connector_pairs",
    ) in i2c_imports
    assert not any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "connector_pin_metadata_matches_inventory"
        for node in ast.walk(i2c_tree)
    )

    assert callable(connector_pin_metadata_matches_inventory)


def test_legacy_and_prepared_candidate_paths_share_required_scanner_inputs() -> None:
    aggregation = HWREPO / "design_lint_candidate_aggregation.py"
    evaluation = HWREPO / "design_lint_evaluation_candidates.py"
    inputs = HWREPO / "design_lint_candidate_inputs.py"

    assert line_count(inputs) < IMPLEMENTATION_MAX_LINES
    scanner_parameters = inspect.signature(
        design_lint_candidate_aggregation.scan_candidates
    ).parameters
    assert tuple(scanner_parameters) == ("inputs",)

    input_parameters = inspect.signature(DesignLintCandidateInputs).parameters
    for group_name in (
        "connector",
        "component",
        "control",
        "power",
        "bus",
        "peer",
        "mapped",
        "pcb",
    ):
        assert input_parameters[group_name].default is inspect.Parameter.empty

    aggregation_tree = ast.parse(aggregation.read_text(encoding="utf-8"))
    legacy_function = next(
        node
        for node in aggregation_tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "candidates"
    )
    legacy_calls = [
        node
        for node in ast.walk(legacy_function)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "scan_candidates"
    ]
    assert len(legacy_calls) == 1
    assert isinstance(legacy_calls[0].args[0], ast.Call)
    assert isinstance(legacy_calls[0].args[0].func, ast.Name)
    assert legacy_calls[0].args[0].func.id == "DesignLintCandidateInputs"

    evaluation_tree = ast.parse(evaluation.read_text(encoding="utf-8"))
    prepared_calls = [
        node
        for node in ast.walk(evaluation_tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "scan_candidate_result"
    ]
    assert len(prepared_calls) == 1
    assert isinstance(prepared_calls[0].args[0], ast.Name)
    assert prepared_calls[0].args[0].id == "candidate_inputs"
    candidate_input_assignments = [
        node
        for node in ast.walk(evaluation_tree)
        if isinstance(node, ast.Assign)
        and any(
            isinstance(target, ast.Name) and target.id == "candidate_inputs"
            for target in node.targets
        )
    ]
    assert len(candidate_input_assignments) == 1
    assignment_value = candidate_input_assignments[0].value
    assert isinstance(assignment_value, ast.Attribute)
    assert assignment_value.attr == "candidate_inputs"
    assert isinstance(assignment_value.value, ast.Name)
    assert assignment_value.value.id == "prepared"

    preparation = HWREPO / "design_lint_candidate_input_preparation.py"
    preparation_tree = ast.parse(preparation.read_text(encoding="utf-8"))
    prepared_input_constructions = [
        node
        for node in ast.walk(preparation_tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "DesignLintCandidateInputs"
    ]
    assert len(prepared_input_constructions) == 1

    candidate_results = HWREPO / "design_lint_candidate_results.py"
    assert line_count(candidate_results) < IMPLEMENTATION_MAX_LINES
    result_tree = ast.parse(candidate_results.read_text(encoding="utf-8"))
    result_type = next(
        node
        for node in result_tree.body
        if isinstance(node, ast.ClassDef) and node.name == "DesignLintCandidateScanResult"
    )
    result_fields = {
        node.target.id
        for node in result_type.body
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name)
    }
    assert result_fields == {
        "candidates",
        "peer_reference_candidates",
        "peer_reference_keys",
        "connector_peer_pin_finding_counts",
        "component_peer_pin_finding_counts",
        "mapped_topology_finding_counts",
    }

    connector_result_owner = HWREPO / "connector_peer_pin_candidate_results.py"
    connector_coordinator = HWREPO / "design_lint_connector_candidates.py"
    evaluation_source = evaluation.read_text(encoding="utf-8")
    assert line_count(connector_result_owner) < IMPLEMENTATION_MAX_LINES
    connector_tree = ast.parse(connector_result_owner.read_text(encoding="utf-8"))
    connector_counts = next(
        node
        for node in connector_tree.body
        if isinstance(node, ast.ClassDef) and node.name == "ConnectorPeerPinFindingCounts"
    )
    assert {
        node.target.id
        for node in connector_counts.body
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name)
    } >= {
        "repeated_function_finding_count",
        "peer_pin_outlier_finding_count",
        "peer_pin_divergence_finding_count",
        "footprint_peer_pin_open_outlier_finding_count",
    }
    connector_source = connector_coordinator.read_text(encoding="utf-8")
    aggregation_source = (HWREPO / "design_lint_candidate_aggregation.py").read_text(
        encoding="utf-8"
    )
    assert "def scan_connector_candidates(" in connector_source
    assert "def scan_connector_candidate_inputs(" in connector_source
    assert "def scan_connector_candidate_scan(" in connector_source
    assert "scan_connector_candidate_scan(" in aggregation_source
    assert "ConnectorCandidateScanInputs(" in aggregation_source
    assert "return_distribution_candidates(" not in aggregation_source
    assert "finding_counts=scan_result.connector_peer_pin_finding_counts" in evaluation_source
    assert "finding_counts=scan_result.component_peer_pin_finding_counts" in evaluation_source
    assert "scan_result.mapped_topology_finding_counts" in evaluation_source
    assert "connector.footprint_named_power_input_all_open" not in evaluation_source
