"""Catalogued fault and control references for power lint rules."""

from types import MappingProxyType

OPEN_DRAIN_CONTROL_PARITY_FIXTURES = MappingProxyType(
    {
        "power.open_drain_control_input_pullup_voltage_review": MappingProxyType(
            {
                "fault_fixtures": (
                    "tests.test_open_drain_control_voltage.test_open_collector_control_pullup_to_different_supply_requests_review",
                    "tests.test_open_drain_control_voltage.test_pullup_voltage_review_adds_detection_over_existing_bias_checks",
                    "tests.test_open_drain_control_voltage_native_fixture_lane.test_native_open_drain_voltage_fault_controls",
                    "tests.test_design_lint_mcp_parity_open_drain_control_voltage.test_open_drain_control_fault_and_control_match_cli_mcp",
                ),
                "valid_control_fixtures": (
                    "tests.test_open_drain_control_voltage.test_equal_or_ambiguous_cases_remain_quiet",
                    "tests.test_open_drain_control_voltage.test_pullup_voltage_review_adds_detection_over_existing_bias_checks",
                    "tests.test_open_drain_control_voltage_native_fixture_lane.test_native_open_drain_voltage_fault_controls",
                    "tests.test_design_lint_mcp_parity_open_drain_control_voltage.test_open_drain_control_fault_and_control_match_cli_mcp",
                ),
                "metamorphic_fixtures": (
                    "tests.test_open_drain_control_voltage.test_open_drain_control_fingerprint_is_stable_under_mapping_reordering",
                    "tests.test_open_drain_control_voltage.test_rule_policy_can_block_disable_or_ignore_exact_finding",
                ),
            }
        ),
    }
)

IC_DECOUPLING_PROJECT_MINIMUM_FIXTURES = MappingProxyType(
    {
        "power.ic_decoupling_below_project_minimum": MappingProxyType(
            {
                "fault_fixtures": (
                    "tests.test_design_lint_mcp_parity_ic_decoupling.test_ic_decoupling_review_matches_between_cli_and_mcp",
                    "tests.test_verify_ic_decoupling_project_minimum.test_project_minimum_fault_reaches_native_depth_gates",
                    "tests.test_verify_ic_decoupling_project_minimum.test_unverifiable_authored_minimum_remains_reviewable",
                ),
                "valid_control_fixtures": (
                    "tests.test_design_lint_mcp_parity_ic_decoupling.test_ic_decoupling_review_matches_between_cli_and_mcp",
                    "tests.test_verify_ic_decoupling_project_minimum.test_sufficient_capacitance_controls_remain_quiet",
                ),
            }
        ),
    }
)

POWER_PATH_PROJECT_GATE_FIXTURES = MappingProxyType(
    {
        "power.mapped_series_path_mismatch": MappingProxyType(
            {
                "fault_fixtures": (
                    "tests.test_verify_mapped_series_power_path.test_mapped_power_path_mismatch_reaches_project_gates",
                    "tests.test_verify_mapped_series_power_path.test_project_policy_controls_mapped_power_path_finding",
                    "tests.test_verify_mapped_series_power_path.test_populated_identity_and_ordering_faults_remain_visible",
                ),
                "valid_control_fixtures": (
                    "tests.test_verify_mapped_series_power_path.test_satisfied_series_path_controls_remain_quiet",
                ),
            }
        ),
    }
)
