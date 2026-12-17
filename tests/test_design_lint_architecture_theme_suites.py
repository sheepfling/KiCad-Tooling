"""Keep lint-themed regression suites small and easy to select."""

from __future__ import annotations

import pytest

from tests.lint_architecture_support import (
    TESTS,
    THEME_SUITE_MAX_LINES,
)
from tests.lint_architecture_support import (
    line_count as _line_count,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.architecture]

SCHEMATIC_GEOMETRY_THEME_SUITES = (
    "test_schematic_geometry_text.py",
    "test_schematic_geometry_symbol_body.py",
    "test_schematic_geometry_pin_proximity.py",
    "test_schematic_geometry_wire_topology.py",
    "test_schematic_geometry_hierarchy.py",
    "test_schematic_geometry_native_text.py",
    "test_schematic_geometry_native_wire_body.py",
    "test_schematic_geometry_native_symbol_body.py",
    "test_schematic_geometry_native_pin_connectivity.py",
    "test_schematic_geometry_native_wire_topology.py",
)
PCB_REFERENCE_PLANE_THEME_SUITES = (
    "test_pcb_reference_plane_geometry.py",
    "test_pcb_reference_plane_layers.py",
    "test_pcb_reference_plane_contract.py",
    "test_ci_hosted_pcb_reference_planes.py",
)
CONNECTOR_COVERAGE_THEME_SUITES = (
    "test_verify_connector_stateful_contacts.py",
    "test_lint_tag_selection_connector_stateful_contacts.py",
    "test_verify_connector_scope_singleton.py",
    "test_lint_tag_selection_connector_scope_singleton.py",
    "test_verify_connector_mapped_supply_domains.py",
    "test_lint_tag_selection_connector_supply_domains.py",
    "test_connector_split_return_peers_native.py",
    "test_connector_peer_unanchored_coverage.py",
    "test_connector_peer_unanchored_coverage_parity.py",
    "test_verify_cross_interface_return_domains.py",
    "test_connector_inventory_coverage.py",
    "test_connector_supply_peer_coverage.py",
    "test_connector_return_role_coverage.py",
    "test_verify_connector_return_distribution.py",
    "test_connector_footprint_named_power_input_all_open.py",
    "test_verify_connector_footprint_peer_unanchored_all_open.py",
    "test_ci_hosted_connector_returns.py",
    "test_ci_hosted_connector_inventory_native.py",
)
CONNECTOR_PEER_HEURISTIC_THEME_SUITES = (
    "test_verify_connector_unconnected_power_output.py",
    "test_lint_tag_selection_connector_unconnected_power_output.py",
    "test_connector_footprint_distinct_voltage_power_input.py",
    "test_connector_footprint_distinct_voltage_power_input_parity.py",
    "test_connector_footprint_distinct_voltage_power_input_native_fixture_lane.py",
)
HOSTED_ORCHESTRATION_THEME_SUITES = ("test_ci_hosted_native_orchestration.py",)
OPEN_DRAIN_THEME_SUITES = ("test_open_drain_bias_fixture_lane.py",)
I2C_ADDRESS_THEME_SUITES = (
    "test_i2c_address_coverage.py",
    "test_i2c_address_collisions.py",
    "test_i2c_address_straps.py",
    "test_i2c_address_contract.py",
    "test_i2c_address_review_native_fixture_lane.py",
    "test_i2c_unmapped_address_pins.py",
    "test_i2c_unmapped_address_pins_native_fixture_lane.py",
)
USB_HOSTED_THEME_SUITES = (
    "test_hosted_usb_requirements.py",
    "test_usb_data_path_native_fixture_lane.py",
    "test_usb_generic_connector_native_fixture_lane.py",
    "test_design_lint_mcp_parity_usb_generic_connector_pair.py",
    "test_usb_generic_connector_pair_review.py",
    "test_usb_generic_connector_native_fixture_registry.py",
    "test_usb_superspeed_peer_reference_native_fixture_lane.py",
)
CAN_GENERIC_CONNECTOR_THEME_SUITES = (
    "test_can_generic_connector_pair_review.py",
    "test_can_generic_connector_native_fixture_lane.py",
    "test_can_generic_connector_native_fixture_registry.py",
    "test_design_lint_mcp_parity_can_generic_connector_pair.py",
)
I2C_GENERIC_CONNECTOR_THEME_SUITES = (
    "test_i2c_generic_connector_pair_review.py",
    "test_i2c_generic_connector_native_fixture_lane.py",
    "test_i2c_generic_connector_native_fixture_registry.py",
    "test_design_lint_mcp_parity_i2c_generic_connector_pair.py",
)
I3C_GENERIC_CONNECTOR_THEME_SUITES = (
    "test_i3c_generic_connector_pair_review.py",
    "test_i3c_generic_connector_native_fixture_lane.py",
    "test_i3c_generic_connector_native_fixture_registry.py",
    "test_design_lint_architecture_i3c_generic_connector.py",
    "test_design_lint_mcp_parity_i3c_generic_connector_pair.py",
)
SPI_GENERIC_CONNECTOR_THEME_SUITES = (
    "test_spi_generic_connector_triad_review.py",
    "test_spi_generic_connector_native_fixture_lane.py",
    "test_spi_generic_connector_native_fixture_registry.py",
    "test_design_lint_architecture_spi_generic_connector.py",
    "test_design_lint_mcp_parity_spi_generic_connector_triad.py",
)
SERIAL_GENERIC_CONNECTOR_THEME_SUITES = (
    "test_serial_generic_connector_pair_review.py",
    "test_serial_generic_connector_native_fixture_lane.py",
    "test_serial_generic_connector_native_fixture_registry.py",
    "test_design_lint_architecture_serial_generic_connector.py",
    "test_design_lint_mcp_parity_serial_generic_connector_pair.py",
)
USB_INLINE_COMPONENT_THEME_SUITES = (
    "test_usb_inline_component_paths.py",
    "test_usb_inline_protection_shunts.py",
    "test_design_lint_mcp_parity_usb_inline_protection_shunts.py",
    "test_usb_data_path_protection_shunts.py",
    "test_design_lint_mcp_parity_usb_protection_shunts.py",
)
POWER_PATH_HOSTED_THEME_SUITES = (
    "test_hosted_power_path_requirements.py",
    "test_power_path_fixture_lane.py",
    "test_power_path_native_fixture_lane.py",
    "test_verify_mapped_series_power_path.py",
    "test_power_path_element_pin_signature.py",
    "test_power_path_forbidden_bypass.py",
    "test_power_path_resistive_bypass.py",
    "test_power_path_resistive_chains.py",
    "test_verify_power_path_resistive_chains.py",
    "test_design_lint_mcp_parity_power_resistive_chains.py",
    "test_verify_power_path_resistive_bypass.py",
    "test_design_lint_mcp_parity_power_resistive_bypass.py",
    "test_verify_power_path_forbidden_bypass.py",
    "test_design_lint_mcp_parity_power_forbidden_bypass.py",
    "test_power_path_endpoint_value.py",
    "test_power_path_element_identity.py",
    "test_verify_power_path_element_identity.py",
    "test_lint_tag_selection_mapped_power_path.py",
    "test_design_lint_architecture_mapped_series_power_path_gate_selectors.py",
)
IC_RAIL_DECOUPLING_THEME_SUITES = (
    "test_ic_rail_capacitor_native_fixture_lane.py",
    "test_verify_ic_rail_without_fitted_capacitor.py",
    "test_verify_ic_decoupling_project_minimum.py",
    "test_design_lint_architecture_ic_rail_capacitor_gate_selectors.py",
    "test_lint_tag_selection_ic_rail_capacitors.py",
)
POWER_INPUT_THEME_SUITES = (
    "test_power_input_source_paths.py",
    "test_power_input_source_anchors.py",
    "test_power_input_policy.py",
)
DIGITAL_PEER_FIXTURE_THEME_SUITES = (
    "test_ci_hosted_digital_peer_spi.py",
    "test_ci_hosted_digital_peer_serial.py",
    "test_ci_hosted_component_peer_power.py",
    "test_digital_peer_spi_voltage_fixture_lane.py",
    "test_digital_peer_serial_voltage_fixture_lane.py",
    "test_digital_peer_serial_reference_fixture_lane.py",
)
NATIVE_INTERFACE_THEME_SUITES = (
    "test_ci_hosted_usb_c_ports.py",
    "test_ci_hosted_stm32.py",
    "test_ci_hosted_control_inputs.py",
    "test_rs485_unconnected_line_native_fixture_lane.py",
)
COMPONENT_PEER_POWER_THEME_SUITES = (
    "test_component_peer_power_input_divergence.py",
    "test_verify_component_peer_power_input.py",
    "test_component_named_peer_power_input_divergence.py",
    "test_component_named_peer_power_input_all_open.py",
    "test_component_named_peer_power_input_all_open_native.py",
    "test_component_peer_power_input_native_fixture_lane.py",
    "test_component_peer_power_fixture_lane.py",
    "test_peer_power_assignment_symbol_groups.py",
    "test_peer_power_assignment_part_id_groups.py",
    "test_peer_power_assignment_cli_mcp.py",
    "test_peer_power_assignment_native.py",
)
COMPONENT_RATING_HOSTED_THEME_SUITES = ("test_component_rating_native_fixture_lane.py",)
COMPONENT_LED_THEME_SUITES = (
    "test_led_rail_native_fixture_lane.py",
    "test_led_current_range.py",
    "test_led_current_native_fixture_lane.py",
    "test_design_lint_mcp_parity_led_current.py",
    "test_design_lint_architecture_led_current_range.py",
)
COMPONENT_POWER_OUTPUT_THEME_SUITES = (
    "test_component_unconnected_power_output.py",
    "test_verify_component_unconnected_power_output.py",
)
COMPONENT_POWER_SUPPLY_THEME_SUITES = ("test_verify_component_unconnected_supply_pin.py",)
POWER_PIN_NET_ROLE_THEME_SUITES = (
    "test_power_pin_net_roles.py",
    "test_power_pin_net_role_native_fixture_lane.py",
    "test_verify_power_pin_net_role_conflict.py",
    "test_design_lint_power_native_gate_architecture.py",
)
COMPONENT_POWER_DOMAIN_THEME_SUITES = (
    "test_component_repeated_supply_pin_native_fixture_lane.py",
    "test_component_repeated_supply_pin_lane_adapter.py",
    "test_verify_component_repeated_supply_pin_function.py",
    "test_lint_tag_selection_component_repeated_supply_pins.py",
    "test_design_lint_architecture_repeated_supply_pin_gate_selectors.py",
    "test_component_same_voltage_power_input_domains.py",
    "test_component_same_voltage_power_input_native_fixture_lane.py",
    "test_design_lint_mcp_parity_same_voltage_power_input.py",
    "test_design_lint_architecture_same_voltage_power_inputs.py",
    "test_verify_component_same_voltage_power_inputs_split.py",
    "test_lint_tag_selection_component_same_voltage_power_inputs.py",
    "test_design_lint_architecture_same_voltage_power_input_gate_selectors.py",
)
RETURN_PATH_COMPONENT_THEME_SUITES = (
    "test_verify_component_unconnected_return_pin.py",
    "test_verify_component_return_pin_domains.py",
    "test_lint_tag_selection_component_repeated_return_pins.py",
    "test_design_lint_architecture_component_repeated_return_pin_gate_selectors.py",
)
THEME_CANDIDATE_INPUT_ARCHITECTURE_SUITES = (
    "test_design_lint_architecture_control_input_models.py",
    "test_design_lint_architecture_power_candidate_inputs.py",
    "test_design_lint_architecture_peer_candidate_inputs.py",
)
TWO_PIN_NATIVE_THEME_SUITES = ("test_two_pin_component_native_fixture_lane.py",)
COMPLEMENTARY_PAIR_THEME_SUITES = (
    "test_complementary_pair_native_fixture_lane.py",
    "test_usb_c_superspeed_lane_pairs.py",
    "test_usb_c_superspeed_lane_labels.py",
)
DC_REFERENCE_NATIVE_THEME_SUITES = ("test_net_dc_reference_native_fixture_lane.py",)
PCB_THEME_SUITES = (
    "test_ci_hosted_pcb_fixture_schedule.py",
    "test_pcb_reference_plane_native_fixture_lane.py",
    "test_pcb_switching_loop_native_fixture_lane.py",
    "test_pcb_return_path_native_fixture_lane.py",
    "test_pcb_decoupling_native_fixture_lane.py",
    "test_pcb_protection_path_native_fixture_lane.py",
    "test_pcb_track_width_native_fixture_lane.py",
    "test_pcb_clearance_minimum.py",
    "test_pcb_clearance_minimum_native.py",
    "test_design_lint_mcp_parity_pcb_clearance_minimum.py",
    "test_design_lint_architecture_pcb_clearance_minimum.py",
    "test_pcb_connection_width_minimum.py",
    "test_pcb_copper_stack.py",
    "test_pcb_board_settings_source_binding.py",
    "test_pcb_board_thickness.py",
    "test_pcb_thermal_spoke_minimum.py",
    "test_pcb_connection_width_minimum_native.py",
    "test_pcb_copper_stack_native.py",
    "test_pcb_board_thickness_native.py",
    "test_pcb_thermal_spoke_minimum_native.py",
    "test_design_lint_mcp_parity_pcb_connection_width_minimum.py",
    "test_design_lint_mcp_parity_pcb_copper_stack.py",
    "test_design_lint_mcp_parity_pcb_board_thickness.py",
    "test_design_lint_mcp_parity_pcb_thermal_spoke_minimum.py",
    "test_design_lint_architecture_pcb_connection_width_minimum.py",
    "test_design_lint_architecture_pcb_copper_stack.py",
    "test_design_lint_architecture_pcb_board_thickness.py",
    "test_design_lint_architecture_pcb_thermal_spoke_minimum.py",
    "test_pcb_copper_edge_clearance_minimum.py",
    "test_pcb_copper_edge_clearance_minimum_native.py",
    "test_pcb_copper_hole_clearance_minimum.py",
    "test_pcb_copper_hole_clearance_minimum_native.py",
    "test_pcb_hole_to_hole_clearance_minimum.py",
    "test_pcb_silkscreen_clearance_minimum.py",
    "test_pcb_silkscreen_clearance_minimum_native.py",
    "test_design_lint_mcp_parity_pcb_silkscreen_clearance_minimum.py",
    "test_design_lint_architecture_pcb_silkscreen_clearance_minimum.py",
    "test_lint_tag_selection_pcb_silkscreen_clearance.py",
    "test_pcb_hole_to_hole_clearance_minimum_native.py",
    "test_design_lint_mcp_parity_pcb_hole_to_hole_clearance_minimum.py",
    "test_design_lint_architecture_pcb_hole_to_hole_clearance_minimum.py",
    "test_lint_tag_selection_pcb_hole_to_hole_clearance.py",
    "test_design_lint_mcp_parity_pcb_copper_edge_clearance_minimum.py",
    "test_design_lint_architecture_pcb_copper_edge_clearance_minimum.py",
    "test_design_lint_mcp_parity_pcb_copper_hole_clearance_minimum.py",
    "test_design_lint_architecture_pcb_copper_hole_clearance_minimum.py",
    "test_pcb_solder_mask_web_minimum.py",
    "test_pcb_solder_mask_web_minimum_native.py",
    "test_design_lint_mcp_parity_pcb_solder_mask_web_minimum.py",
    "test_design_lint_architecture_pcb_solder_mask_web_minimum.py",
    "test_pcb_silkscreen_text_height_minimum.py",
    "test_pcb_silkscreen_text_height_minimum_native.py",
    "test_design_lint_mcp_parity_pcb_silkscreen_text_height_minimum.py",
    "test_design_lint_architecture_pcb_silkscreen_text_height_minimum.py",
    "test_lint_tag_selection_pcb_silkscreen_text_height.py",
    "test_pcb_silkscreen_text_thickness_minimum.py",
    "test_pcb_silkscreen_text_thickness_minimum_native.py",
    "test_design_lint_mcp_parity_pcb_silkscreen_text_thickness_minimum.py",
    "test_design_lint_architecture_pcb_silkscreen_text_thickness_minimum.py",
    "test_lint_tag_selection_pcb_silkscreen_text_thickness.py",
    "test_lint_tag_selection_pcb_solder_mask_web.py",
    "test_lint_tag_selection_pcb_copper_edge_clearance.py",
    "test_pcb_switching_loop_geometry.py",
    "test_pcb_switching_loop_routes.py",
    "test_pcb_access_pad_aperture.py",
    "test_pcb_access_fixture_lane.py",
    "test_pcb_access_native_fixture_lane.py",
    "test_pcb_drc_coverage.py",
    "test_pcb_dru_rule_without_constraint.py",
    "test_pcb_dru_rule_without_constraint_native.py",
    "test_pcb_dru_duplicate_rule_names.py",
    "test_pcb_dru_duplicate_rule_names_native.py",
    "test_pcb_dru_conflicting_severities.py",
    "test_pcb_dru_conflicting_severities_native.py",
    "test_design_lint_mcp_parity_pcb_dru_duplicate_rule_names.py",
    "test_design_lint_mcp_parity_pcb_dru_conflicting_severities.py",
    "test_pcb_dru_item_type_case_native.py",
    "test_pcb_signal_path_coverage.py",
    "test_pcb_signal_path_edge_clearance.py",
    "test_pcb_signal_path_evidence.py",
    "test_pcb_signal_path_mcp_parity.py",
    "test_ci_hosted_pcb_return_paths.py",
    "test_pcb_dru_rule_review.py",
    "test_pcb_drc_global_severity_review.py",
    "test_pcb_drill_minimum.py",
    "test_pcb_drill_minimum_native.py",
    "test_design_lint_mcp_parity_pcb_drill_minimum.py",
    "test_design_lint_architecture_pcb_drill_minimum.py",
    "test_pcb_microvia_drill_minimum.py",
    "test_pcb_microvia_drill_minimum_native.py",
    "test_design_lint_mcp_parity_pcb_microvia_drill_minimum.py",
    "test_design_lint_architecture_pcb_microvia_drill_minimum.py",
    "test_pcb_via_annular_width_minimum.py",
    "test_pcb_via_annular_width_minimum_native.py",
    "test_design_lint_mcp_parity_pcb_via_annular_width_minimum.py",
    "test_design_lint_architecture_pcb_via_annular_width.py",
    "test_pcb_warning_default_drc_ignored.py",
    "test_design_lint_mcp_parity_pcb_warning_default_drc_ignored.py",
    "test_pcb_signal_integrity_drc_severity.py",
    "test_design_lint_mcp_parity_pcb_signal_integrity_drc_severity.py",
)


def test_design_lint_theme_suites_stay_below_review_limit() -> None:
    modules = sorted(
        path
        for path in (
            *TESTS.glob("test_design_lint_*.py"),
            *(
                TESTS / name
                for name in (
                    *PCB_THEME_SUITES,
                    *SCHEMATIC_GEOMETRY_THEME_SUITES,
                    *PCB_REFERENCE_PLANE_THEME_SUITES,
                    *CONNECTOR_COVERAGE_THEME_SUITES,
                    *CONNECTOR_PEER_HEURISTIC_THEME_SUITES,
                    *HOSTED_ORCHESTRATION_THEME_SUITES,
                    *OPEN_DRAIN_THEME_SUITES,
                    *I2C_ADDRESS_THEME_SUITES,
                    *USB_HOSTED_THEME_SUITES,
                    *CAN_GENERIC_CONNECTOR_THEME_SUITES,
                    *I2C_GENERIC_CONNECTOR_THEME_SUITES,
                    *I3C_GENERIC_CONNECTOR_THEME_SUITES,
                    *SPI_GENERIC_CONNECTOR_THEME_SUITES,
                    *SERIAL_GENERIC_CONNECTOR_THEME_SUITES,
                    *USB_INLINE_COMPONENT_THEME_SUITES,
                    *POWER_PATH_HOSTED_THEME_SUITES,
                    *IC_RAIL_DECOUPLING_THEME_SUITES,
                    *POWER_INPUT_THEME_SUITES,
                    *DIGITAL_PEER_FIXTURE_THEME_SUITES,
                    *NATIVE_INTERFACE_THEME_SUITES,
                    *COMPONENT_PEER_POWER_THEME_SUITES,
                    *COMPONENT_RATING_HOSTED_THEME_SUITES,
                    *COMPONENT_LED_THEME_SUITES,
                    *COMPONENT_POWER_OUTPUT_THEME_SUITES,
                    *COMPONENT_POWER_SUPPLY_THEME_SUITES,
                    *POWER_PIN_NET_ROLE_THEME_SUITES,
                    *COMPONENT_POWER_DOMAIN_THEME_SUITES,
                    *RETURN_PATH_COMPONENT_THEME_SUITES,
                    *THEME_CANDIDATE_INPUT_ARCHITECTURE_SUITES,
                    *TWO_PIN_NATIVE_THEME_SUITES,
                    *COMPLEMENTARY_PAIR_THEME_SUITES,
                    *DC_REFERENCE_NATIVE_THEME_SUITES,
                )
            ),
        )
    )
    assert modules, "Design-lint theme suites should be discoverable."

    module_sizes = {path.name: _line_count(path) for path in modules}
    oversized = {
        name: lines for name, lines in module_sizes.items() if lines >= THEME_SUITE_MAX_LINES
    }

    assert not oversized, (
        "Split design-lint theme suites at the 500-line review threshold; "
        f"oversized suites: {oversized}"
    )
