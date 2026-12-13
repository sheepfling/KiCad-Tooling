"""Focused selector cases for connector peer voltage-context reviews."""

from __future__ import annotations

CONNECTOR_VOLTAGE_RULE_NODE_CASES = (
    (
        "connector.footprint_distinct_voltage_power_input_unanchored",
        "tests/test_connector_footprint_distinct_voltage_power_input.py::test_unanchored_peer_power_inputs_add_voltage_context_when_generic_lint_stays_quiet",
    ),
    (
        "connector.footprint_distinct_voltage_power_input_unanchored",
        "tests/test_connector_footprint_distinct_voltage_power_input_parity.py::test_distinct_voltage_connector_power_input_matches_cli_and_mcp",
    ),
    (
        "connector.footprint_distinct_voltage_power_input_unanchored",
        "tests/test_connector_footprint_distinct_voltage_power_input_native_fixture_lane.py::test_native_distinct_voltage_connector_fault_and_control_repeatably",
    ),
    (
        "connector.footprint_same_voltage_power_input_unanchored",
        "tests/test_connector_footprint_same_voltage_power_input.py::test_unanchored_peer_power_inputs_with_equal_voltage_labels_are_reviewed",
    ),
    (
        "connector.footprint_same_voltage_power_input_unanchored",
        "tests/test_connector_footprint_same_voltage_power_input_parity.py::test_unanchored_same_voltage_power_input_matches_cli_and_mcp",
    ),
    (
        "connector.footprint_same_voltage_power_input_unanchored",
        "tests/test_connector_footprint_same_voltage_power_input_native_fixture_lane.py::test_native_same_voltage_connector_power_inputs_fault_and_control_repeatably",
    ),
)
