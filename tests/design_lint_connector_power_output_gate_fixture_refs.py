"""Catalog references for generic connector power-output gate coverage."""

from types import MappingProxyType

CONNECTOR_POWER_OUTPUT_GATE_FIXTURE_REFS = MappingProxyType(
    {
        "connector.unconnected_power_output": MappingProxyType(
            {
                "fault_fixtures": (
                    "tests.test_connector_unconnected_power_output.test_unassigned_generic_connector_power_output_contacts_are_reviewed",
                    "tests.test_connector_unconnected_power_output.test_generic_connector_power_output_fault_and_control_on_pinned_native_versions",
                    "tests.test_design_lint_mcp_parity_connector_power_output.test_generic_connector_power_output_review_cli_mcp_parity",
                    "tests.test_verify_connector_unconnected_power_output.test_open_generic_power_outputs_reach_both_project_gates",
                    "tests.test_verify_connector_unconnected_power_output.test_project_policy_controls_open_power_outputs_at_both_gates",
                ),
                "valid_control_fixtures": (
                    "tests.test_connector_unconnected_power_output.test_valid_and_out_of_scope_contacts_do_not_emit_the_rule",
                    "tests.test_connector_unconnected_power_output.test_generic_connector_power_output_fault_and_control_on_pinned_native_versions",
                    "tests.test_connector_unconnected_power_output.test_project_can_block_ignore_or_disable_the_review",
                    "tests.test_design_lint_mcp_parity_connector_power_output.test_generic_connector_power_output_review_cli_mcp_parity",
                    "tests.test_verify_connector_unconnected_power_output.test_assigned_generic_power_outputs_are_quiet_gate_controls",
                ),
            }
        )
    }
)
