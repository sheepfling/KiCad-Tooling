"""Keep pin membership and assignments on the shared netlist index owner."""

from __future__ import annotations

import ast

import pytest

from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.evidence_lint,
    pytest.mark.component_lint,
    pytest.mark.connector_lint,
    pytest.mark.interface_lint,
    pytest.mark.power_lint,
    pytest.mark.architecture,
]


def _function(tree: ast.Module, name: str) -> ast.FunctionDef:
    return next(
        node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == name
    )


def _imports_indexes(tree: ast.Module, names: set[str]) -> bool:
    return any(
        isinstance(node, ast.ImportFrom)
        and node.level == 1
        and node.module == "netlist_pin_assignments"
        and names <= {alias.name for alias in node.names}
        for node in tree.body
    )


def _calls(function: ast.FunctionDef, name: str) -> bool:
    return any(
        isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == name
        for node in ast.walk(function)
    )


def _call_count(function: ast.FunctionDef, name: str) -> int:
    return sum(
        isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == name
        for node in ast.walk(function)
    )


def _assigns_attribute(
    function: ast.FunctionDef,
    target_name: str,
    owner_name: str,
    attribute_name: str,
) -> bool:
    return any(
        isinstance(node, ast.Assign)
        and any(
            isinstance(target, ast.Name) and target.id == target_name for target in node.targets
        )
        and isinstance(node.value, ast.Attribute)
        and node.value.attr == attribute_name
        and isinstance(node.value.value, ast.Name)
        and node.value.value.id == owner_name
        for node in ast.walk(function)
    )


def _reads_net_membership(function: ast.FunctionDef) -> bool:
    return any(
        isinstance(node, ast.Attribute)
        and node.attr == "nets"
        and isinstance(node.value, ast.Name)
        and node.value.id == "observed"
        for node in ast.walk(function)
    )


def _iterates_observed_net_map(function: ast.FunctionDef) -> bool:
    return any(
        isinstance(node, (ast.For, ast.comprehension))
        and isinstance(node.iter, ast.Call)
        and isinstance(node.iter.func, ast.Attribute)
        and node.iter.func.attr in {"items", "values"}
        and isinstance(node.iter.func.value, ast.Attribute)
        and node.iter.func.value.attr == "nets"
        and isinstance(node.iter.func.value.value, ast.Name)
        and node.iter.func.value.value.id == "observed"
        for node in ast.walk(function)
    )


def _iterates_observed_net_items(function: ast.FunctionDef) -> bool:
    return any(
        isinstance(node, (ast.For, ast.comprehension))
        and isinstance(node.iter, ast.Call)
        and isinstance(node.iter.func, ast.Attribute)
        and node.iter.func.attr == "items"
        and isinstance(node.iter.func.value, ast.Attribute)
        and node.iter.func.value.attr == "nets"
        and isinstance(node.iter.func.value.value, ast.Name)
        and node.iter.func.value.value.id == "observed"
        for node in ast.walk(function)
    )


def _reads_observed_net_pins(function: ast.FunctionDef) -> bool:
    return any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "get"
        and isinstance(node.func.value, ast.Attribute)
        and node.func.value.attr == "nets"
        and isinstance(node.func.value.value, ast.Name)
        and node.func.value.value.id == "observed"
        for node in ast.walk(function)
    )


def test_component_pin_checks_reuse_exact_and_casefolded_assignment_indexes() -> None:
    path = HWREPO / "component_pin_patterns.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    folded = _function(tree, "_unconnected_generic_power_component_pins")
    exact_open = _function(tree, "unconnected_named_component_pins")
    exact_grouping = _function(tree, "component_supply_pins_on_different_nets")

    assert line_count(path) < IMPLEMENTATION_MAX_LINES
    assert _imports_indexes(tree, {"netlist_exact_pin_net_index", "netlist_pin_net_index"})
    assert _calls(folded, "netlist_pin_net_index")
    assert _calls(exact_open, "netlist_exact_pin_net_index")
    assert _calls(exact_grouping, "netlist_exact_pin_net_index")
    assert not any(_reads_net_membership(item) for item in (folded, exact_open, exact_grouping))


def test_connector_contact_rating_reuses_shared_pin_evidence() -> None:
    path = HWREPO / "connector_contact_ratings.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    function = _function(tree, "connector_contact_rating_checks")

    assert line_count(path) < IMPLEMENTATION_MAX_LINES
    assert _imports_indexes(tree, {"netlist_pin_evidence_index"})
    assert _calls(function, "netlist_pin_evidence_index")
    assert _assigns_attribute(function, "pin_nets", "pin_evidence", "net_assignments")
    assert _assigns_attribute(function, "known_pins", "pin_evidence", "known_pin_keys")
    assert not _reads_net_membership(function)


def test_external_protection_reuses_shared_casefolded_pin_assignments() -> None:
    path = HWREPO / "external_protection.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    function = _function(tree, "evaluate_request")

    assert _imports_indexes(tree, {"netlist_pin_net_index"})
    assert _calls(function, "netlist_pin_net_index")
    assert not _reads_net_membership(function)


def test_tx_output_sharing_reuses_shared_casefolded_pin_assignments() -> None:
    path = HWREPO / "signal_pair_tx_output_sharing.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    function = _function(tree, "tx_output_sharing_groups")

    assert line_count(path) < IMPLEMENTATION_MAX_LINES
    assert _imports_indexes(tree, {"netlist_pin_net_index"})
    assert _calls(function, "netlist_pin_net_index")
    assert not _reads_net_membership(function)


def test_led_topology_uses_shared_assignments_and_native_reverse_membership() -> None:
    path = HWREPO / "led_heuristics.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    direct_rails = _function(tree, "leds_directly_between_positive_and_return_nets")
    driven_without_resistor = _function(
        tree, "leds_directly_driven_without_visible_series_resistor"
    )
    net_roles = _function(tree, "_net_roles")

    assert line_count(path) < IMPLEMENTATION_MAX_LINES
    assert _imports_indexes(tree, {"netlist_pin_net_index"})
    assert _calls(direct_rails, "netlist_pin_net_index")
    assert _calls(driven_without_resistor, "netlist_pin_net_index")
    assert not _iterates_observed_net_map(direct_rails)
    assert not _iterates_observed_net_map(driven_without_resistor)
    assert _reads_observed_net_pins(net_roles)
    assert not any(
        isinstance(node, ast.ClassDef) and node.name == "LedNetAssignmentIndex"
        for node in tree.body
    )


def test_test_access_reuses_shared_pin_evidence_and_native_pin_inventory() -> None:
    path = HWREPO / "test_access.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    function = _function(tree, "evaluate_test_access_checks")

    assert _imports_indexes(tree, {"netlist_pin_evidence_index"})
    assert _calls(function, "netlist_pin_evidence_index")
    assert _assigns_attribute(function, "pin_nets", "pin_evidence", "net_assignments")
    assert _assigns_attribute(function, "known_pins", "pin_evidence", "all_reported_pin_keys")
    assert _assigns_attribute(function, "pin_types", "pin_evidence", "electrical_types_by_pin_key")
    assert not _iterates_observed_net_items(function)
    assert not _iterates_observed_net_map(function)
    assert not any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "setdefault"
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == "pin_nets"
        for node in ast.walk(function)
    )


def test_ic_decoupling_uses_the_shared_assignment_index_for_capacitor_nets() -> None:
    path = HWREPO / "power_decoupling.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    function = _function(tree, "ic_power_rails_without_fitted_capacitors")

    assert line_count(path) < IMPLEMENTATION_MAX_LINES
    assert _imports_indexes(tree, {"netlist_pin_net_index"})
    assert _calls(function, "netlist_pin_net_index")
    assert not _iterates_observed_net_map(function)
    assert _reads_observed_net_pins(function)


def test_i2c_voltage_coverage_routes_one_shared_assignment_index() -> None:
    path = HWREPO / "i2c_pullup_voltage_coverage.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    function = _function(tree, "i2c_pullup_voltage_coverage")

    assert line_count(path) < IMPLEMENTATION_MAX_LINES
    assert _imports_indexes(tree, {"NetlistPinNetIndex", "netlist_pin_net_index"})
    assert _calls(function, "netlist_pin_net_index")
    assert not _iterates_observed_net_map(function)
    assert not _reads_net_membership(function)
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "unmapped_i2c_responders"
        and any(
            keyword.arg == "pin_nets"
            and isinstance(keyword.value, ast.Name)
            and keyword.value.id == "pin_nets"
            for keyword in node.keywords
        )
        for node in ast.walk(function)
    )


def test_power_sequence_checks_reuse_one_casefolded_assignment_index() -> None:
    path = HWREPO / "power_sequences.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    lookup = _function(tree, "_pin_nets")
    endpoint = _function(tree, "_endpoint_issues")
    cycles = _function(tree, "power_sequence_observed_enable_cycles")
    mismatches = _function(tree, "power_sequence_mismatches")

    assert line_count(path) < IMPLEMENTATION_MAX_LINES
    assert _imports_indexes(tree, {"NetlistPinNetIndex", "netlist_pin_net_index"})
    assert [argument.arg for argument in lookup.args.args] == ["pin_nets", "pin"]
    assert isinstance(lookup.args.args[0].annotation, ast.Name)
    assert lookup.args.args[0].annotation.id == "NetlistPinNetIndex"
    assert _call_count(cycles, "netlist_pin_net_index") == 1
    assert _call_count(mismatches, "netlist_pin_net_index") == 1
    assert not _reads_net_membership(lookup)
    assert not _iterates_observed_net_map(lookup)
    assert not _reads_net_membership(endpoint)
    assert _calls(endpoint, "_pin_nets")
    assert all(
        isinstance(call.args[0], ast.Name) and call.args[0].id == "pin_nets"
        for call in ast.walk(endpoint)
        if isinstance(call, ast.Call)
        and isinstance(call.func, ast.Name)
        and call.func.id == "_pin_nets"
    )
    assert not _iterates_observed_net_map(cycles)
    assert not _iterates_observed_net_map(mismatches)


def test_unmapped_i2c_responders_uses_shared_pin_assignments() -> None:
    path = HWREPO / "i2c_addressing.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    function = _function(tree, "unmapped_i2c_responders")

    assert line_count(path) < IMPLEMENTATION_MAX_LINES
    assert _imports_indexes(tree, {"NetlistPinNetIndex", "netlist_pin_net_index"})
    assert _calls(function, "netlist_pin_net_index")
    assert not _iterates_observed_net_map(function)


def test_i2c_voltage_compatibility_reuses_one_shared_pin_assignment_index() -> None:
    path = HWREPO / "i2c_pullup_contract.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    checks = _function(tree, "i2c_pullup_checks")
    compatibility = _function(tree, "_i2c_pullup_voltage_compatibility_check")
    index_parameter = next(arg for arg in compatibility.args.kwonlyargs if arg.arg == "pin_nets")

    assert line_count(path) < IMPLEMENTATION_MAX_LINES
    assert _imports_indexes(tree, {"NetlistPinNetIndex", "netlist_pin_net_index"})
    assert _calls(checks, "netlist_pin_net_index")
    assert isinstance(index_parameter.annotation, ast.Name)
    assert index_parameter.annotation.id == "NetlistPinNetIndex"
    assert not _iterates_observed_net_map(compatibility)
    assert not _reads_net_membership(compatibility)
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "_i2c_pullup_voltage_compatibility_check"
        and any(
            keyword.arg == "pin_nets"
            and isinstance(keyword.value, ast.Name)
            and keyword.value.id == "pin_nets"
            for keyword in node.keywords
        )
        for node in ast.walk(checks)
    )


def test_i2c_capacitance_scope_reuses_the_shared_pin_assignment_index() -> None:
    path = HWREPO / "i2c_pullup_capacitance.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    capacitance = _function(tree, "i2c_pullup_capacitance_check")
    index_parameter = next(arg for arg in capacitance.args.kwonlyargs if arg.arg == "pin_nets")

    assert line_count(path) < IMPLEMENTATION_MAX_LINES
    assert _imports_indexes(tree, {"NetlistPinNetIndex"})
    assert isinstance(index_parameter.annotation, ast.Name)
    assert index_parameter.annotation.id == "NetlistPinNetIndex"
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "get"
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == "pin_nets"
        for node in ast.walk(capacitance)
    )
    assert not any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "setdefault"
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == "pin_nets"
        for node in ast.walk(capacitance)
    )
    assert not any(
        isinstance(node, ast.Name) and node.id == "pin_nets" and isinstance(node.ctx, ast.Store)
        for node in ast.walk(capacitance)
    )

    parent_path = HWREPO / "i2c_pullup_contract.py"
    parent_tree = ast.parse(parent_path.read_text(encoding="utf-8"), filename=parent_path.name)
    parent = _function(parent_tree, "i2c_pullup_checks")
    assert _calls(parent, "netlist_pin_net_index")
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "i2c_pullup_capacitance_check"
        and any(
            keyword.arg == "pin_nets"
            and isinstance(keyword.value, ast.Name)
            and keyword.value.id == "pin_nets"
            for keyword in node.keywords
        )
        for node in ast.walk(parent)
    )


@pytest.mark.parametrize(
    ("path", "function_name", "uses_native_net_to_pin_lookup"),
    [
        ("bus_signal_pairs.py", "complementary_signal_gaps", False),
        ("i2c_pullup_heuristics.py", "_i2c_bus_pin_assignments", False),
        ("connector_coverage.py", "evaluate", False),
        ("connector_coverage.py", "source_matched_connector_pin_evidence", False),
        ("can_line_polarity.py", "can_line_polarity_label_candidates", True),
        ("spi_data_label.py", "spi_data_polarity_label_candidates", False),
        (
            "design_lint_interfaces_usb_data_polarity.py",
            "usb_data_polarity_label_candidates",
            True,
        ),
    ],
)
def test_exact_pin_assignment_consumers_use_shared_index(
    path: str, function_name: str, uses_native_net_to_pin_lookup: bool
) -> None:
    source = HWREPO / path
    tree = ast.parse(source.read_text(encoding="utf-8"), filename=source.name)
    function = _function(tree, function_name)

    assert line_count(source) < IMPLEMENTATION_MAX_LINES
    assert _imports_indexes(tree, {"netlist_exact_pin_net_index"})
    assert _calls(function, "netlist_exact_pin_net_index")
    assert not _iterates_observed_net_map(function)
    if uses_native_net_to_pin_lookup:
        assert _reads_observed_net_pins(function)
    else:
        assert not _reads_net_membership(function)


@pytest.mark.parametrize(
    ("path", "function_name", "assignment_name"),
    [
        ("component_power_ratings.py", "component_power_rating_checks", "pin_net_index"),
        ("component_voltage_ratings.py", "component_voltage_rating_checks", "pin_nets"),
        ("digital_peer_voltages.py", "digital_peer_voltage_checks", "pin_nets"),
        ("mosfet_stress.py", "_terminal_checks", "pin_nets"),
        ("power_connectivity.py", "power_connectivity_checks", "pin_net_index"),
        ("rs485_heuristics.py", "rs485_checks", "pin_nets"),
        ("serial_heuristics.py", "serial_peer_checks", "pin_nets"),
        ("spi_contract.py", "spi_checks", "pin_nets"),
    ],
)
def test_pin_assignment_consumers_use_shared_pin_evidence(
    path: str, function_name: str, assignment_name: str
) -> None:
    source = HWREPO / path
    tree = ast.parse(source.read_text(encoding="utf-8"), filename=source.name)
    function = _function(tree, function_name)

    assert _imports_indexes(tree, {"netlist_pin_evidence_index"})
    assert _calls(function, "netlist_pin_evidence_index")
    assert _assigns_attribute(function, assignment_name, "pin_evidence", "net_assignments")
    assert _assigns_attribute(function, "known_pins", "pin_evidence", "known_pin_keys")
    assert not _reads_net_membership(function)


def test_named_rail_evidence_reuses_shared_pin_assignments() -> None:
    path = HWREPO / "named_rail_pin_evidence.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    source_match = _function(tree, "named_rail_pin_evidence_matches_source")
    candidate_scan = _function(tree, "assigned_named_rail_ic_pins")

    assert line_count(path) < IMPLEMENTATION_MAX_LINES
    assert _imports_indexes(tree, {"netlist_pin_net_index"})
    assert _calls(source_match, "netlist_pin_net_index")
    assert _calls(candidate_scan, "netlist_pin_net_index")
    assert not _iterates_observed_net_map(source_match)
    assert not _iterates_observed_net_map(candidate_scan)
    assert not _reads_net_membership(source_match)
    assert not _reads_net_membership(candidate_scan)


def test_two_pin_candidates_and_revalidation_share_pin_assignments() -> None:
    path = HWREPO / "two_pin_components.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    source_match = _function(tree, "two_pin_component_is_current")
    candidate_scan = _function(tree, "two_pin_components_on_same_net")

    assert line_count(path) < IMPLEMENTATION_MAX_LINES
    assert _imports_indexes(tree, {"netlist_pin_net_index"})
    assert _calls(source_match, "netlist_pin_net_index")
    assert _calls(candidate_scan, "netlist_pin_net_index")
    assert not _iterates_observed_net_map(source_match)
    assert not _iterates_observed_net_map(candidate_scan)
    assert not _reads_net_membership(source_match)
    assert not _reads_net_membership(candidate_scan)


def test_connector_return_coverage_uses_exact_pin_assignments() -> None:
    path = HWREPO / "connector_return_pins.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    coverage = _function(tree, "connectors_without_connected_return")

    assert line_count(path) < IMPLEMENTATION_MAX_LINES
    assert _imports_indexes(tree, {"netlist_exact_pin_net_index"})
    assert _calls(coverage, "netlist_exact_pin_net_index")
    assert not _iterates_observed_net_map(coverage)
    assert not _reads_net_membership(coverage)


def test_serial_peer_scans_reuse_shared_casefolded_assignments() -> None:
    path = HWREPO / "serial_participants.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    direct_links = _function(tree, "directly_linked_serial_peers")
    unmapped = _function(tree, "unmapped_serial_peers")

    assert line_count(path) < IMPLEMENTATION_MAX_LINES
    assert _imports_indexes(tree, {"netlist_pin_net_index"})
    assert _calls(direct_links, "netlist_pin_net_index")
    assert _calls(unmapped, "netlist_pin_net_index")
    assert not _reads_net_membership(direct_links)
    assert _reads_net_membership(unmapped)
    assert not any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "setdefault"
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == "pin_nets"
        for node in ast.walk(unmapped)
    )
