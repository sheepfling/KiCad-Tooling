"""Keep representative lint selectors focused on their catalogued cases."""

from __future__ import annotations

import pytest

from tests.design_lint_rule_selector_connector_unanchored_all_open_cases import (
    CONNECTOR_UNANCHORED_ALL_OPEN_RULE_NODE_CASES,
)
from tests.design_lint_rule_selector_connector_unanchored_cases import (
    CONNECTOR_UNANCHORED_RULE_NODE_CASES,
)
from tests.design_lint_rule_selector_connector_voltage_cases import (
    CONNECTOR_VOLTAGE_RULE_NODE_CASES,
)
from tests.design_lint_rule_selector_power_cases import POWER_RULE_NODE_CASES
from tests.design_lint_rule_selector_support import collect_rule_nodes

pytestmark = [pytest.mark.design_lint, pytest.mark.architecture]


RULE_NODE_CASES = (
    *CONNECTOR_UNANCHORED_ALL_OPEN_RULE_NODE_CASES,
    *CONNECTOR_VOLTAGE_RULE_NODE_CASES,
    *POWER_RULE_NODE_CASES,
    (
        "connector.footprint_peer_pin_function_metadata_incomplete",
        "tests/test_design_lint_determinism_connector_peer_function_metadata.py::test_peer_function_metadata_fault_and_control_reports_are_hashseed_stable",
    ),
    (
        "pcb.custom_drc_text_variable_review",
        "tests/test_pcb_dru_text_variable_review.py::test_variable_severity_is_reviewed_without_an_authored_map",
    ),
    (
        "pcb.custom_drc_text_variable_review",
        "tests/test_design_lint_mcp_parity_pcb_dru_text_variable.py::test_custom_drc_substitution_review_matches_cli_and_mcp",
    ),
    (
        "pcb.custom_drc_rule_without_constraint",
        "tests/test_pcb_dru_rule_without_constraint.py::test_rule_without_direct_constraint_requests_source_bound_review",
    ),
    (
        "pcb.custom_drc_rule_without_constraint",
        "tests/test_design_lint_mcp_parity_pcb_dru_rule_without_constraint.py::test_unconstrained_custom_rule_review_matches_cli_and_mcp",
    ),
    (
        "pcb.custom_drc_rule_without_constraint",
        "tests/test_pcb_dru_rule_without_constraint_native.py::test_unconstrained_rule_does_not_prevent_terminal_sentinel",
    ),
    (
        "pcb.custom_drc_duplicate_rule_name",
        "tests/test_pcb_dru_duplicate_rule_names.py::test_duplicate_rule_names_request_source_bound_review_per_exact_name",
    ),
    (
        "pcb.custom_drc_duplicate_rule_name",
        "tests/test_pcb_dru_duplicate_rule_names.py::test_unique_names_case_variants_and_comments_are_quiet",
    ),
    (
        "pcb.custom_drc_duplicate_rule_name",
        "tests/test_design_lint_mcp_parity_pcb_dru_duplicate_rule_names.py::test_duplicate_custom_rule_name_review_matches_cli_and_mcp",
    ),
    (
        "pcb.custom_drc_duplicate_rule_name",
        "tests/test_pcb_dru_duplicate_rule_names_native.py::test_duplicate_and_unique_rule_names_reach_native_sentinel",
    ),
    (
        "pcb.custom_drc_casefold_rule_name_collision",
        "tests/test_pcb_dru_casefold_rule_name_collisions.py::test_distinct_casefolded_names_request_source_bound_review_per_group",
    ),
    (
        "pcb.custom_drc_casefold_rule_name_collision",
        "tests/test_pcb_dru_casefold_rule_name_collisions.py::test_distinct_names_and_comment_text_are_a_control",
    ),
    (
        "pcb.custom_drc_casefold_rule_name_collision",
        "tests/test_design_lint_mcp_parity_pcb_dru_casefold_rule_name.py::test_casefold_rule_name_review_matches_cli_and_mcp",
    ),
    (
        "component.same_voltage_power_inputs_split",
        "tests/test_component_same_voltage_power_input_domains.py::test_split_distinct_supply_functions_on_equal_voltage_labels_are_reviewed",
    ),
    (
        "component.same_voltage_power_inputs_split",
        "tests/test_design_lint_mcp_parity_same_voltage_power_input.py::test_same_voltage_power_input_review_matches_between_cli_and_mcp",
    ),
    (
        "power.pin_function_net_role_conflict",
        "tests/test_power_pin_net_roles.py::test_positive_supply_pin_on_return_net",
    ),
    (
        "power.regulator_required_passive_topology_mismatch",
        "tests/test_regulator_required_passives.py::test_missing_required_compensation_passive_is_reviewed",
    ),
    (
        "power.named_supply_pin_on_negative_rail",
        "tests/test_power_negative_rail.py::test_named_supply_pin_on_negative_rail_is_reviewed",
    ),
    (
        "power.mapped_sequence_dependency_mismatch",
        "tests/test_power_sequence_native_fixture_lane.py::test_control_fault_and_cycle_repeat_on_pinned_kicad_versions",
    ),
    (
        "net.connector_capacitor_only_no_dc_anchor",
        "tests/test_design_lint_dc_reference.py::test_connector_capacitor_only_net_requests_dc_reference_review",
    ),
    (
        "net.numbered_returns",
        "tests/test_numbered_interface_returns.py::test_usb_and_serial_port_returns_are_grouped_by_protocol_stem",
    ),
    (
        "net.numbered_returns",
        "tests/test_protocol_return_name_groups.py::test_compact_can_i2c_and_spi_return_families_are_reviewed_separately",
    ),
    (
        "net.numbered_returns",
        "tests/test_protocol_return_name_groups.py::test_generic_numbered_identifier_prefixes_are_reviewed",
    ),
    (
        "net.numbered_returns",
        "tests/test_protocol_return_name_groups.py::test_delimited_ascii_identifier_prefixes_are_reviewed",
    ),
    (
        "connector.return_domains_across_interfaces",
        "tests/test_connector_return_domains_across_interfaces.py::test_split_unindexed_connector_returns_are_visible_as_an_opt_in_review",
    ),
    (
        "connector.return_domains_across_interfaces",
        "tests/test_design_lint_mcp_parity_cross_interface_return_domains.py::test_cross_interface_return_review_matches_cli_and_mcp",
    ),
    (
        "connector.return_domains_across_interfaces",
        "tests/test_connector_return_domains_native_fixture_lane.py::test_native_cross_interface_return_fault_and_common_control_are_repeatable",
    ),
    (
        "connector.unconnected_supply_pin",
        "tests/test_design_lint_power_pin_patterns.py::TestDesignLintPowerPinPatterns::test_unconnected_supply_and_return_pins_without_a_peer_are_reported",
    ),
    (
        "connector.generic_peer_pin_all_open",
        "tests/test_connector_peer_pin_all_open.py::test_all_open_generic_passive_peer_pin_is_opt_in_review",
    ),
    (
        "connector.peer_pin_assignment_divergence",
        "tests/test_connector_split_return_peers_native.py::test_native_four_peer_db9_split_returns_review_and_common_returns_clear",
    ),
    (
        "connector.generic_peer_pin_all_open",
        "tests/test_connector_signal_peer_pin_all_open.py::test_all_open_generic_signal_peer_pin_is_opt_in_review",
    ),
    *CONNECTOR_UNANCHORED_RULE_NODE_CASES,
    (
        "bus.i2c_missing_pullup",
        "tests/test_design_lint_i2c_missing_pullups.py::test_connecting_one_line_leaves_only_the_other_pullup_missing",
    ),
    (
        "bus.i2c_low_equivalent_resistance",
        "tests/test_design_lint_i2c_equivalent_resistance.py::test_i2c_parallel_pullups_are_reviewed_by_nominal_equivalent_resistance",
    ),
    (
        "bus.i2c_multiple_pullup_rail_families",
        "tests/test_design_lint_i2c_pullup_rail_families.py::test_same_family_rails_remain_valid_controls[sda_rails0-scl_rails0]",
    ),
    (
        "bus.i2c_signal_label_role_mismatch",
        "tests/test_i2c_signal_label_roles.py::test_crossed_i2c_line_labels_are_reviewed_while_both_pins_stay_assigned",
    ),
    (
        "bus.serial_tx_rx_same_net",
        "tests/test_serial_tx_rx_same_net.py::test_same_net_uart_tx_rx_pair_is_reviewed_and_full_duplex_control_is_quiet",
    ),
    (
        "bus.ethernet_management_same_net",
        "tests/test_ethernet_management_same_net.py::test_same_net_mdc_mdio_requests_review_and_separate_control_is_quiet",
    ),
    (
        "bus.ethernet_management_same_net",
        "tests/test_ethernet_management_same_net_native_fixture_lane.py::test_native_ethernet_management_same_net_fault_and_control_repeat",
    ),
    (
        "bus.ethernet_management_same_net",
        "tests/test_design_lint_mcp_parity_ethernet_management_same_net.py::test_ethernet_management_same_net_cli_mcp_parity",
    ),
    (
        "bus.serial_endpoint_role_collision",
        "tests/test_serial_endpoint_role_collision.py::test_same_role_tx_and_rx_endpoint_pairs_request_review",
    ),
    (
        "bus.serial_signal_on_named_rail",
        "tests/test_serial_signal_named_rail.py::test_project_policy_and_exact_ignore_control_the_review",
    ),
    (
        "bus.spi_signal_on_named_rail",
        "tests/test_spi_signal_named_rail.py::test_neutral_labels_and_unsupported_spi_functions_are_quiet",
    ),
    (
        "bus.can_signal_on_named_rail",
        "tests/test_can_signal_named_rail.py::test_neutral_labels_and_unsupported_functions_are_quiet",
    ),
    (
        "bus.can_line_on_named_rail",
        "tests/test_can_line_named_rail.py::test_neutral_rail_labels_and_non_line_functions_are_quiet",
    ),
    (
        "bus.ethernet_signal_on_named_rail",
        "tests/test_ethernet_signal_named_rail.py::test_neutral_labels_and_unsupported_functions_are_quiet",
    ),
    (
        "bus.ethernet_management_signal_on_named_rail",
        "tests/test_ethernet_management_signal_named_rail.py::test_neutral_rail_names_and_unrecognized_functions_are_quiet",
    ),
    (
        "bus.ethernet_management_unconnected_pin",
        "tests/test_ethernet_management_unconnected_pins.py::test_open_management_member_is_localized_beside_its_assigned_peer",
    ),
    (
        "bus.ethernet_data_unconnected_pin",
        "tests/test_ethernet_data_unconnected_pins.py::test_open_data_pair_pin_is_localized_beside_assigned_mate",
    ),
    (
        "bus.usb_signal_on_named_rail",
        "tests/test_usb_signal_named_rail.py::test_neutral_net_labels_do_not_request_review",
    ),
    (
        "bus.usb_c_cc_signal_on_named_rail",
        "tests/test_usb_c_cc_named_rail.py::test_neutral_labels_and_non_cc_functions_are_quiet",
    ),
    (
        "bus.usb_c_cc_same_net",
        "tests/test_usb_c_cc_same_net.py::test_dnp_open_ambiguous_duplicate_and_incomplete_evidence_is_skipped",
    ),
    (
        "bus.usb_c_sbu_signal_on_named_rail",
        "tests/test_usb_c_sbu_named_rail.py::test_neutral_labels_and_unrecognized_functions_are_quiet",
    ),
    (
        "bus.usb_c_sbu_unconnected_pin",
        "tests/test_usb_c_sbu_unconnected_pin.py::test_both_connected_and_both_open_pairs_are_quiet",
    ),
    (
        "bus.usb_c_sbu_same_net",
        "tests/test_usb_c_sbu_unconnected_pin.py::test_distinct_nets_dnp_connector_duplicate_and_incomplete_inputs_are_quiet",
    ),
    (
        "bus.i3c_signal_on_named_rail",
        "tests/test_i3c_signal_named_rail.py::test_neutral_labels_mismatched_channels_and_unsupported_functions_are_controls",
    ),
    (
        "bus.i3c_sda_scl_same_net",
        "tests/test_i3c_signal_same_net.py::test_dnp_open_duplicate_mismatched_channel_and_incomplete_inventory_are_skipped",
    ),
    (
        "bus.i3c_unconnected_pin",
        "tests/test_i3c_unconnected_pins.py::test_all_open_and_both_assigned_pairs_are_quiet",
    ),
    (
        "bus.serial_tx_rx_label_mismatch",
        "tests/test_serial_tx_rx_label_mismatch.py::test_opposite_uart_labels_are_reviewed_while_pins_remain_separate",
    ),
    (
        "bus.rs485_data_direction_label_mismatch",
        "tests/test_rs485_data_direction_label_mismatch.py::test_crossed_driver_and_receiver_labels_are_reviewed",
    ),
    (
        "bus.rs485_data_input_output_same_net",
        "tests/test_rs485_data_input_output_same_net.py::test_explicit_rs485_driver_input_and_receiver_output_on_one_net_are_reviewed",
    ),
    (
        "bus.rs485_generic_connector_pair_review",
        "tests/test_rs485_generic_connector_pair_review.py::test_generic_contacts_on_exact_identified_rs485_pair_emit_review",
    ),
    (
        "bus.rs485_ab_same_net",
        "tests/test_rs485_ab_same_net.py::test_explicit_rs485_a_b_pins_on_one_net_request_review",
    ),
    (
        "bus.rs485_signal_on_named_rail",
        "tests/test_rs485_signal_named_rail.py::test_explicit_rs485_data_pins_on_named_rails_request_review[U1.1-GND-D-tx]",
    ),
    (
        "bus.rs485_line_on_named_rail",
        "tests/test_rs485_line_named_rail.py::test_explicit_rs485_line_pins_on_named_rails_request_review[U1.1-GND-A-a-U1.2]",
    ),
    (
        "bus.rs485_line_label_mismatch",
        "tests/test_rs485_line_label_mismatch.py::test_crossed_explicit_rs485_line_labels_request_review_with_pin_evidence",
    ),
    (
        "bus.rs485_unconnected_data_pin",
        "tests/test_rs485_unconnected_data_pins.py::test_open_rs485_data_pin_emits_pair_identity_and_net_evidence",
    ),
    (
        "bus.rs485_unconnected_line_pin",
        "tests/test_rs485_unconnected_line_pins.py::test_one_open_line_is_localized_with_its_assigned_pair_member",
    ),
    (
        "bus.serial_tx_outputs_share_net",
        "tests/test_serial_tx_output_sharing.py::test_multiple_fitted_transmit_functions_on_one_net_are_reviewed",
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
        "connector.peer_power_input_open_assignment",
        "tests/test_design_lint_connector_named_power_input_peers.py::test_open_named_power_input_on_one_connector_symbol_alias_is_reviewed",
    ),
    (
        "connector.peer_power_input_named_all_open",
        "tests/test_design_lint_connector_named_power_input_peers.py::test_named_power_input_open_on_every_connector_alias_is_reviewed",
    ),
    (
        "connector.peer_power_input_named_assignment_divergence",
        "tests/test_design_lint_connector_named_power_input_divergence.py::test_named_power_input_aliases_on_distinct_nets_are_reviewed",
    ),
    (
        "connector.peer_power_output_open_assignment",
        "tests/test_design_lint_connector_named_power_output_peers.py::test_open_named_power_output_on_one_connector_symbol_alias_is_reviewed",
    ),
    (
        "connector.peer_power_output_named_all_open",
        "tests/test_design_lint_connector_named_power_output_peers.py::test_named_power_output_open_on_every_connector_alias_is_reviewed",
    ),
    (
        "connector.peer_power_output_named_assignment_divergence",
        "tests/test_design_lint_connector_named_power_output_divergence.py::test_named_power_output_aliases_on_distinct_nets_are_reviewed",
    ),
    (
        "bus.spi_peer_voltage_review",
        "tests/test_design_lint_peer_voltage.py::test_spi_peer_voltage_prompt_requires_unambiguous_native_evidence",
    ),
    (
        "bus.spi_chip_select_inputs_share_net",
        "tests/test_spi_shared_chip_select.py::test_multiple_fitted_device_select_inputs_on_one_net_are_reviewed",
    ),
    (
        "bus.spi_data_outputs_share_net",
        "tests/test_spi_shared_data_outputs.py::test_multiple_fitted_spi_data_outputs_on_one_net_are_reviewed",
    ),
    (
        "bus.spi_clock_control_data_same_net",
        (
            "tests/test_spi_clock_control_same_net.py::"
            "test_bounded_spi_clock_control_and_data_aliases_keep_channel_identity"
        ),
    ),
    (
        "bus.usb_dp_dm_same_net",
        (
            "tests/test_usb_data_same_net.py::"
            "test_usb_data_pins_on_same_net_are_reviewed_and_separate_lines_are_control"
        ),
    ),
    (
        "bus.usb_c_superspeed_lane_label_mismatch",
        "tests/test_usb_c_superspeed_lane_labels.py::test_cross_lane_labels_are_localized_against_native_connector_functions",
    ),
    (
        "bus.usb_c_cc_controller_same_net",
        "tests/test_usb_c_cc_same_net.py::test_controller_cc1_cc2_shared_net_requests_review_with_separated_control",
    ),
    (
        "bus.usb_c_cc_endpoint_crossed",
        "tests/test_usb_c_cc_endpoint_pairing.py::test_crossed_connector_controller_cc_assignments_request_review",
    ),
    (
        "bus.spi_clock_chip_select_same_net",
        (
            "tests/test_spi_clock_chip_select_same_net.py::"
            "test_same_channel_spi_clock_and_chip_select_sharing_one_net_is_reviewed"
        ),
    ),
    (
        "bus.spi_clock_select_label_mismatch",
        (
            "tests/test_spi_clock_select_label_mismatch.py::"
            "test_crossed_spi_clock_select_labels_are_reviewed"
        ),
    ),
    (
        "bus.can_tx_rx_same_net",
        (
            "tests/test_can_tx_rx_same_net.py::"
            "test_explicit_same_channel_can_tx_rx_pins_on_one_net_are_reviewed"
        ),
    ),
    (
        "bus.can_tx_outputs_share_net",
        (
            "tests/test_can_tx_output_sharing.py::"
            "test_multiple_fitted_can_tx_functions_on_one_net_are_reviewed"
        ),
    ),
    (
        "bus.can_tx_rx_label_mismatch",
        (
            "tests/test_can_tx_rx_label_mismatch.py::"
            "test_explicit_can_tx_rx_functions_on_opposite_role_labels_are_reviewed"
        ),
    ),
    (
        "bus.serial_peer_voltage_review",
        "tests/test_design_lint_serial_peer_voltage.py::test_serial_peer_voltage_prompt_requires_matching_role_and_unambiguous_native_evidence",
    ),
    (
        "schematic.coincident_text_anchors",
        "tests/test_design_lint_schematic_text.py::test_coincident_text_anchor_rule_is_configurable_and_review_only_by_default",
    ),
    (
        "component.mosfet_gate_direct_drive",
        "tests/test_mosfet_gate_direct_drive.py::test_output_capable_pin_directly_sharing_gate_net_is_reviewed",
    ),
    (
        "pcb.mechanical_edge_clearance_rule_coverage",
        "tests/test_design_lint_determinism_pcb_mechanical_edge.py::test_mechanical_edge_fault_and_control_reports_are_source_bound_and_deterministic",
    ),
    (
        "connector.return_supply_scope_singleton",
        "tests/test_design_lint_determinism_connector_scope_singletons.py::test_return_scope_singleton_fault_and_control_reports_are_deterministic",
    ),
    (
        "connector.return_supply_scope_singleton",
        "tests/test_design_lint_mcp_parity_connector_supply_domains.py::test_singleton_supply_scope_finding_matches_between_cli_and_mcp",
    ),
    (
        "connector.mapped_interface_other_unassigned",
        "tests/test_design_lint_determinism_mapped_interface_other_unassigned.py::test_other_contact_fault_and_control_reports_are_deterministic",
    ),
)


def test_rule_markers_select_catalogued_cases_without_external_checkout() -> None:
    result = collect_rule_nodes(tuple(sorted({rule_id for rule_id, _ in RULE_NODE_CASES})))
    assert result.returncode == 0, result.stdout + result.stderr
    for _, expected_node in RULE_NODE_CASES:
        assert expected_node in result.stdout
    assert "tests/test_power_paths.py::" not in result.stdout


@pytest.mark.parametrize(
    ("rule_id", "selected_node"),
    (
        (
            "component.peer_power_output_unconnected",
            "tests/test_design_lint_mcp_parity_peer_pins.py::test_peer_power_output_unconnected_lint_cli_mcp_parity",
        ),
        (
            "component.peer_signal_output_unconnected",
            "tests/test_design_lint_mcp_parity_peer_pins.py::test_peer_signal_output_unconnected_lint_cli_mcp_parity",
        ),
        (
            "component.peer_signal_input_unconnected",
            "tests/test_design_lint_mcp_parity_peer_pins.py::test_peer_signal_input_unconnected_lint_cli_mcp_parity",
        ),
        (
            "component.peer_bidirectional_pin_unconnected",
            "tests/test_design_lint_mcp_parity_peer_pins.py::test_peer_bidirectional_pin_unconnected_lint_cli_mcp_parity",
        ),
    ),
)
def test_peer_pin_rule_selector_collects_only_its_parity_case(
    rule_id: str,
    selected_node: str,
) -> None:
    result = collect_rule_nodes(rule_id)
    assert result.returncode == 0, result.stdout + result.stderr
    selected_peer_cases = {
        line
        for line in result.stdout.splitlines()
        if line.startswith("tests/test_design_lint_mcp_parity_peer_pins.py::test_peer_")
    }
    assert selected_peer_cases == {selected_node}


def test_rule_selector_filters_parametrized_peer_identity_cases() -> None:
    result = collect_rule_nodes("component.peer_signal_input_unconnected")
    assert result.returncode == 0, result.stdout + result.stderr
    selected_identity_cases = {
        line
        for line in result.stdout.splitlines()
        if line.startswith("tests/test_peer_component_pin_identity.py::")
    }
    assert selected_identity_cases == {
        "tests/test_peer_component_pin_identity.py::test_shared_part_id_aliases_cover_each_typed_peer_rule[input-IN-component.peer_signal_input_unconnected]",
        "tests/test_peer_component_pin_identity.py::test_shared_part_id_peer_pin_assignment_matches_between_cli_and_mcp[signal-input]",
        "tests/test_peer_component_pin_identity.py::test_shared_part_id_aliases_accept_identical_generic_pin_metadata[input-component.peer_signal_input_unconnected]",
        "tests/test_peer_component_pin_identity.py::test_shared_part_id_aliases_skip_mismatched_pin_functions[input-IN-component.peer_signal_input_unconnected]",
    }


def test_serial_reference_rule_selects_its_exact_native_regressions() -> None:
    rule_id = "bus.serial_peer_reference_review"
    result = collect_rule_nodes(rule_id)
    assert result.returncode == 0, result.stdout + result.stderr
    for function in (
        "test_serial_peer_voltage_fault_and_controls_by_native_version",
        "test_serial_connector_and_optical_isolation_boundaries_by_native_version",
        "test_serial_label_alias_fault_and_control_by_native_version",
        "test_serial_peer_normalized_netlists_match_across_native_versions",
    ):
        assert f"tests/test_ci_hosted_digital_peer_serial.py::{function}" in result.stdout
    assert "tests/test_power_paths.py::" not in result.stdout
