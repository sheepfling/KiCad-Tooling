"""Guard canonical source pin-index routes for peer-pin analysis."""

from __future__ import annotations

import ast

import pytest

from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [
    pytest.mark.architecture,
    pytest.mark.design_lint,
]

_CASEFOLDED_CONSUMERS = (
    ("component_peer_pin_scan.py", "scan_component_peer_pin_assignments"),
    ("component_power_input_peer_scan.py", "scan_component_peer_power_input_assignments"),
    ("component_peer_pin_findings.py", "component_peer_power_pin_assignment_divergences"),
    ("connector_peer_pin_scan.py", "scan_connector_part_id_peer_pins"),
    ("connector_peer_pin_findings.py", "connector_peer_pin_assignment_divergences"),
    ("connector_peer_pin_all_open.py", "all_open_generic_connector_peer_pin_candidates"),
)
_EXACT_CONSUMERS = (
    ("connector_peer_pin_coverage.py", "connector_peer_pin_heuristic_coverage"),
    ("connector_peer_pin_findings.py", "connector_peer_pin_assignment_outliers"),
)
_OBSERVED_PIN_NUMBER_CONSUMERS = (
    ("connector_peer_pin_scan.py", "scan_connector_part_id_peer_pins"),
    ("connector_peer_pin_all_open.py", "all_open_generic_connector_peer_pin_candidates"),
    ("connector_peer_pin_coverage.py", "connector_peer_pin_heuristic_coverage"),
)
_CONTROL_INPUT_ASSIGNMENT_CONSUMERS = (
    ("control_input_inventory.py", "connected_control_inputs_without_visible_rail_resistor"),
)
_CONTROL_INPUT_EVIDENCE_CONSUMERS = (("control_input_checks.py", "control_input_checks"),)
_COMPONENT_RATING_CONSUMERS = (("component_voltage_ratings.py", "component_voltage_rating_checks"),)
_OCCURRENCE_CONSUMERS = (("component_pin_types.py", "fitted_output_pins_on_net"),)
_PROTOCOL_PEER_CONSUMERS = (
    ("can_peer_heuristics.py", "can_peer_assignment_divergences"),
    ("can_peer_reference_scan.py", "scan_can_peer_references"),
    ("i2c_peer_reference_scan.py", "scan_i2c_peer_references"),
    ("rs485_peer_reference_scan.py", "scan_rs485_peer_references"),
    ("spi_peer_reference_scan.py", "scan_spi_peer_references"),
    ("serial_peer_reference_domains.py", "pin_index"),
)
_UNCONNECTED_PROTOCOL_CONSUMERS = (
    ("can_unconnected_direction_pins.py", "unconnected_can_direction_pins"),
    ("i2c_unconnected_pins.py", "unconnected_i2c_signal_pins"),
    ("i3c_unconnected_pins.py", "unconnected_i3c_signal_pins"),
    ("spi_unconnected_data_pins.py", "unconnected_spi_data_function_pins"),
    ("spi_unconnected_clock_pin.py", "unconnected_spi_clock_function_pins"),
    ("serial_unconnected_pins.py", "unconnected_serial_function_pins"),
    ("bus_ethernet_unconnected_data.py", "ethernet_data_unconnected_pin_candidates"),
    (
        "bus_ethernet_unconnected_management.py",
        "ethernet_management_unconnected_pin_candidates",
    ),
    ("usb_unconnected_data.py", "unconnected_usb_data_pins"),
)
_PROTOCOL_SAME_NET_CONSUMERS = (
    ("can_tx_rx_same_net.py", "can_tx_rx_same_net_candidates"),
    ("i2c_same_net.py", "i2c_sda_scl_same_net_candidates"),
    ("i3c_same_net.py", "i3c_sda_scl_same_net_candidates"),
    ("rs485_same_net.py", "rs485_data_input_output_same_net_candidates"),
    ("serial_same_net.py", "serial_tx_rx_same_net_candidates"),
)
_EXACT_BUS_CONTRACT_CONSUMERS = (
    ("can_termination_heuristics.py", "recognized_can_signal_pairs"),
    ("can_termination_contract.py", "can_termination_checks"),
    ("usb_c_contract.py", "usb_c_checks"),
)
_USB_DATA_PATH_CONSUMERS = (("usb_data_paths.py", "usb_data_path_mismatches"),)
_MAPPED_COMPONENT_PATH_CONSUMERS = (
    ("crystal_networks.py", "scan_crystal_network_map"),
    ("oscillator_output_paths.py", "oscillator_output_path_mismatches"),
    ("rc_filters.py", "scan_rc_filter_map"),
)
_MAPPED_POWER_PATH_CONSUMERS = (("power_paths.py", "power_path_mismatches"),)


def _assert_index_route(
    module_name: str,
    function_name: str,
    index_name: str,
    *,
    expected_calls: int | None = None,
) -> None:
    path = HWREPO / module_name
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=module_name)
    function = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == function_name
    )
    imports_index = any(
        isinstance(node, ast.ImportFrom)
        and node.level == 1
        and node.module == "netlist_pin_assignments"
        and any(alias.name == index_name for alias in node.names)
        for node in tree.body
    )
    index_calls = [
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == index_name
        for node in ast.walk(function)
    ]

    assert line_count(path) < IMPLEMENTATION_MAX_LINES
    assert imports_index
    assert any(index_calls)
    if expected_calls is not None:
        assert sum(index_calls) == expected_calls


def _assert_assignment_lookup_uses_typed_index(
    module_name: str,
    function_name: str,
    projection_name: str,
) -> None:
    path = HWREPO / module_name
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=module_name)
    function = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == function_name
    )
    index_parameter = next(arg for arg in function.args.args if arg.arg == "pin_net_index")
    imports_projection = any(
        isinstance(node, ast.ImportFrom)
        and node.level == 1
        and node.module == "netlist_pin_assignments"
        and any(alias.name == projection_name for alias in node.names)
        for node in tree.body
    )
    uses_projection = any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == projection_name
        for node in ast.walk(function)
    )

    assert isinstance(index_parameter.annotation, ast.Name)
    assert index_parameter.annotation.id == "NetlistPinNetIndex"
    assert imports_projection
    assert uses_projection


@pytest.mark.component_lint
@pytest.mark.connector_lint
def test_peer_pin_services_select_the_canonical_pin_identity_contract() -> None:
    for module_name, function_name in _CASEFOLDED_CONSUMERS:
        _assert_index_route(module_name, function_name, "netlist_pin_net_index")

    for module_name, function_name in _EXACT_CONSUMERS:
        _assert_index_route(module_name, function_name, "netlist_exact_pin_net_index")


@pytest.mark.connector_lint
def test_peer_pin_inventory_checks_use_shared_native_presence_projection() -> None:
    for module_name, function_name in _OBSERVED_PIN_NUMBER_CONSUMERS:
        _assert_index_route(
            module_name,
            function_name,
            "netlist_observed_pin_numbers_by_reference",
        )


@pytest.mark.interface_lint
@pytest.mark.power_lint
def test_control_input_services_use_their_canonical_pin_evidence_indexes() -> None:
    for module_name, function_name in _CONTROL_INPUT_ASSIGNMENT_CONSUMERS:
        _assert_index_route(module_name, function_name, "netlist_pin_net_index")
    for module_name, function_name in _CONTROL_INPUT_EVIDENCE_CONSUMERS:
        _assert_index_route(module_name, function_name, "netlist_pin_evidence_index")


@pytest.mark.component_lint
def test_component_voltage_checks_use_the_canonical_pin_assignment_index() -> None:
    for module_name, function_name in _COMPONENT_RATING_CONSUMERS:
        _assert_index_route(
            module_name,
            function_name,
            "netlist_pin_evidence_index",
            expected_calls=1,
        )


@pytest.mark.component_lint
def test_component_output_peer_lookup_uses_occurrence_preserving_assignments() -> None:
    module_name, function_name = _OCCURRENCE_CONSUMERS[0]
    _assert_index_route(module_name, function_name, "netlist_pin_net_assignments")

    path = HWREPO / module_name
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=module_name)
    function = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == function_name
    )
    assignment_index = next(
        node
        for node in function.body
        if isinstance(node, ast.AnnAssign)
        and isinstance(node.target, ast.Name)
        and node.target.id == "nets_by_pin"
    )
    assert isinstance(assignment_index.annotation, ast.Name)
    assert assignment_index.annotation.id == "NetlistPinNetAssignmentsByPin"

    imports_contract = any(
        isinstance(node, ast.ImportFrom)
        and node.level == 1
        and node.module == "netlist_pin_assignments"
        and any(alias.name == "NetlistPinNetAssignmentsByPin" for alias in node.names)
        for node in tree.body
    )
    assert imports_contract


@pytest.mark.interface_lint
def test_protocol_peer_scans_use_the_canonical_pin_assignment_index() -> None:
    for module_name, function_name in _PROTOCOL_PEER_CONSUMERS:
        _assert_index_route(module_name, function_name, "netlist_pin_net_index")


@pytest.mark.interface_lint
def test_unconnected_protocol_scans_use_the_canonical_pin_assignment_index() -> None:
    for module_name, function_name in _UNCONNECTED_PROTOCOL_CONSUMERS:
        _assert_index_route(module_name, function_name, "netlist_pin_net_index")


@pytest.mark.interface_lint
def test_protocol_same_net_scans_use_the_canonical_pin_assignment_index() -> None:
    for module_name, function_name in _PROTOCOL_SAME_NET_CONSUMERS:
        _assert_index_route(module_name, function_name, "netlist_pin_net_index")


@pytest.mark.interface_lint
def test_bus_contracts_select_the_canonical_native_pin_key_contract() -> None:
    for module_name, function_name in _EXACT_BUS_CONTRACT_CONSUMERS:
        _assert_index_route(module_name, function_name, "netlist_exact_pin_net_index")

    _assert_index_route(
        "can_termination_contract.py",
        "_can_midpoint_capacitor_check",
        "netlist_pin_evidence_index",
    )


@pytest.mark.interface_lint
def test_usb_data_path_evaluation_routes_pin_assignments_through_one_typed_index() -> None:
    module_name, function_name = _USB_DATA_PATH_CONSUMERS[0]
    _assert_index_route(module_name, function_name, "netlist_pin_net_index")

    path = HWREPO / module_name
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=module_name)
    service = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == function_name
    )
    index_calls = [
        node
        for node in ast.walk(service)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "netlist_pin_net_index"
    ]
    assert len(index_calls) == 1
    pin_nets = next(
        node
        for node in service.body
        if isinstance(node, ast.AnnAssign)
        and isinstance(node.target, ast.Name)
        and node.target.id == "pin_nets"
    )
    assert isinstance(pin_nets.annotation, ast.Name)
    assert pin_nets.annotation.id == "NetlistPinNetIndex"
    assert isinstance(pin_nets.value, ast.IfExp)
    assert isinstance(pin_nets.value.test, ast.Attribute)
    assert isinstance(pin_nets.value.test.value, ast.Name)
    assert pin_nets.value.test.value.id == "path_map"
    assert pin_nets.value.test.attr == "interfaces"
    assert isinstance(pin_nets.value.body, ast.Call)
    assert isinstance(pin_nets.value.body.func, ast.Name)
    assert pin_nets.value.body.func.id == "netlist_pin_net_index"
    assert isinstance(pin_nets.value.orelse, ast.Call)
    assert isinstance(pin_nets.value.orelse.func, ast.Name)
    assert pin_nets.value.orelse.func.id == "NetlistPinNetIndex"

    assigned_nets = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "_assigned_nets"
    )
    index_parameter = next(arg for arg in assigned_nets.args.args if arg.arg == "pin_nets")
    assert isinstance(index_parameter.annotation, ast.Name)
    assert index_parameter.annotation.id == "NetlistPinNetIndex"
    assignment_lookups = [
        node
        for node in ast.walk(service)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "_assigned_nets"
    ]
    assert assignment_lookups
    assert all(
        len(node.args) == 2 and isinstance(node.args[0], ast.Name) and node.args[0].id == "pin_nets"
        for node in assignment_lookups
    )


@pytest.mark.return_path_lint
def test_grounding_checks_use_the_exact_native_pin_assignment_index() -> None:
    _assert_index_route("electrical.py", "grounding_checks", "netlist_exact_pin_net_index")


@pytest.mark.connector_lint
def test_pin_relationship_checks_use_the_exact_native_pin_assignment_index() -> None:
    _assert_index_route("electrical.py", "pin_relationship_checks", "netlist_exact_pin_net_index")


@pytest.mark.interface_lint
def test_serial_peer_index_declares_the_shared_pin_key_contract() -> None:
    path = HWREPO / "serial_peer_reference_types.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    record = next(
        node
        for node in tree.body
        if isinstance(node, ast.ClassDef) and node.name == "SerialPeerPinIndex"
    )
    pin_nets = next(
        node
        for node in record.body
        if isinstance(node, ast.AnnAssign)
        and isinstance(node.target, ast.Name)
        and node.target.id == "pin_nets"
    )
    assert isinstance(pin_nets.annotation, ast.Name)
    assert pin_nets.annotation.id == "NetlistPinNetIndex"


@pytest.mark.interface_lint
@pytest.mark.power_lint
def test_bootstrap_recognition_reuses_the_connected_control_input_index() -> None:
    path = HWREPO / "control_input_inventory.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    bootstrap = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "_bootstrap_power_pin_keys"
    )
    index_parameter = next(arg for arg in bootstrap.args.args if arg.arg == "pin_nets")
    assert isinstance(index_parameter.annotation, ast.Name)
    assert index_parameter.annotation.id == "NetlistPinNetIndex"

    connected = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef)
        and node.name == "connected_control_inputs_without_visible_rail_resistor"
    )
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "_bootstrap_power_pin_keys"
        and len(node.args) == 2
        and isinstance(node.args[1], ast.Name)
        and node.args[1].id == "pin_nets"
        for node in ast.walk(connected)
    )


@pytest.mark.power_lint
def test_ic_rail_gap_review_uses_the_typed_pin_assignment_index() -> None:
    _assert_index_route(
        "power_decoupling.py",
        "ic_power_rails_without_fitted_capacitors",
        "netlist_pin_net_index",
    )
    path = HWREPO / "power_decoupling.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    function = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef)
        and node.name == "ic_power_rails_without_fitted_capacitors"
    )
    pin_nets = [
        node
        for node in function.body
        if isinstance(node, ast.AnnAssign)
        and isinstance(node.target, ast.Name)
        and node.target.id == "pin_nets"
    ]

    assert len(pin_nets) == 1
    assert isinstance(pin_nets[0].annotation, ast.Name)
    assert pin_nets[0].annotation.id == "NetlistPinNetIndex"
    assert isinstance(pin_nets[0].value, ast.Call)
    assert isinstance(pin_nets[0].value.func, ast.Name)
    assert pin_nets[0].value.func.id == "netlist_pin_net_index"


@pytest.mark.component_lint
def test_mapped_component_paths_reuse_one_typed_pin_assignment_index() -> None:
    for module_name, function_name in _MAPPED_COMPONENT_PATH_CONSUMERS:
        _assert_index_route(
            module_name,
            function_name,
            "netlist_pin_net_index",
            expected_calls=1,
        )
    _assert_assignment_lookup_uses_typed_index(
        "crystal_networks.py", "_entry", "netlist_pin_nets_sorted"
    )
    _assert_assignment_lookup_uses_typed_index(
        "oscillator_output_paths.py", "_path_issues", "netlist_pin_nets_casefold_sorted"
    )
    _assert_assignment_lookup_uses_typed_index("rc_filters.py", "_entry", "netlist_pin_nets_sorted")
    _assert_assignment_lookup_uses_typed_index(
        "rc_filters.py", "_unlisted_parallel_components", "netlist_pin_nets_sorted"
    )


@pytest.mark.power_lint
def test_mapped_power_paths_reuse_one_typed_pin_assignment_index() -> None:
    for module_name, function_name in _MAPPED_POWER_PATH_CONSUMERS:
        _assert_index_route(
            module_name,
            function_name,
            "netlist_pin_net_index",
            expected_calls=1,
        )
        _assert_assignment_lookup_uses_typed_index(
            module_name, "_component_issues", "netlist_pin_nets_sorted"
        )


@pytest.mark.interface_lint
def test_open_output_bias_scan_uses_typed_assignments_and_unique_net_names() -> None:
    path = HWREPO / "open_drain_heuristics.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    function = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "open_output_bias_gaps"
    )
    assert any(
        isinstance(node, ast.ImportFrom)
        and node.level == 1
        and node.module == "casefold_mapping_lookup"
        and any(alias.name == "casefolded_unique_index" for alias in node.names)
        for node in tree.body
    )
    _assert_index_route(
        "open_drain_heuristics.py",
        "open_output_bias_gaps",
        "netlist_pin_net_index",
        expected_calls=1,
    )
    pin_nets = next(
        node
        for node in function.body
        if isinstance(node, ast.AnnAssign)
        and isinstance(node.target, ast.Name)
        and node.target.id == "pin_nets"
    )
    unique_names = next(
        node
        for node in function.body
        if isinstance(node, ast.Assign)
        and any(
            isinstance(target, ast.Name) and target.id == "net_names" for target in node.targets
        )
    )
    assert isinstance(pin_nets.annotation, ast.Name)
    assert pin_nets.annotation.id == "NetlistPinNetIndex"
    assert isinstance(unique_names.value, ast.Call)
    assert isinstance(unique_names.value.func, ast.Name)
    assert unique_names.value.func.id == "casefolded_unique_index"
    assert not any(
        isinstance(node, ast.Name) and node.id in {"nets_by_pin", "pins_by_net", "actual_net_names"}
        for node in ast.walk(function)
    )
