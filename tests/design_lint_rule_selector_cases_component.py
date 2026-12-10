"""Focused design-lint selector cases for the component theme."""

from __future__ import annotations

COMPONENT_RULE_NODE_CASES = (
    (
        "component.same_voltage_power_inputs_split",
        "tests/test_component_same_voltage_power_input_domains.py::test_split_distinct_supply_functions_on_equal_voltage_labels_are_reviewed",
    ),
    (
        "component.same_voltage_power_inputs_split",
        "tests/test_design_lint_mcp_parity_same_voltage_power_input.py::test_same_voltage_power_input_review_matches_between_cli_and_mcp",
    ),
    (
        "component.led_directly_across_supply_and_return",
        "tests/test_design_lint_led_topology.py::test_led_non_matching_topologies_remain_valid_controls[series-resistor]",
    ),
    (
        "component.peer_power_input_named_assignment_divergence",
        "tests/test_component_named_peer_power_input_divergence.py::test_named_peer_power_input_split_is_reviewed_with_controls",
    ),
    (
        "component.peer_power_input_named_all_open",
        "tests/test_component_named_peer_power_input_all_open.py::test_named_peer_power_input_open_on_every_peer_is_reviewed",
    ),
    (
        "component.mosfet_gate_direct_drive",
        "tests/test_mosfet_gate_direct_drive.py::test_output_capable_pin_directly_sharing_gate_net_is_reviewed",
    ),
)
