"""Focused fault/control references for the generic connector power-input gate."""

from types import MappingProxyType

CONNECTOR_POWER_INPUT_GATE_FIXTURE_REFS = MappingProxyType(
    {
        "connector.unconnected_power_input": MappingProxyType(
            {
                "fault_fixtures": (
                    "tests.test_design_lint_mcp_parity_connector_coverage.test_design_lint_connector_coverage_and_review_lifecycle",
                    "tests.test_design_lint_power_pin_patterns.TestDesignLintPowerPinPatterns.test_power_input_aliases_use_typed_rule_instead_of_generic_all_open_hint",
                    "tests.test_connector_generic_power_input_all_open_native.test_native_generic_power_input_fault_and_control_repeat",
                    "tests.test_verify_connector_unconnected_power_input.test_generic_unconnected_power_input_fault_reaches_project_gates",
                ),
                "valid_control_fixtures": (
                    "tests.test_design_lint_power_pin_patterns.TestDesignLintPowerPinPatterns.test_power_input_aliases_use_typed_rule_instead_of_generic_all_open_hint",
                    "tests.test_design_lint_power_pin_patterns.TestDesignLintPowerPinPatterns.test_generic_connector_power_input_supports_policy_block_ignore_and_off",
                    "tests.test_verify_connector_unconnected_power_input.test_assigned_generic_power_inputs_are_quiet_gate_controls",
                    "tests.test_connector_generic_power_input_all_open_native.test_native_generic_power_input_fault_and_control_repeat",
                ),
            }
        )
    }
)
