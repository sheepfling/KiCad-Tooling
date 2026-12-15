"""Fault, control, and metamorphic selectors for connector power peers."""

from types import MappingProxyType

CONNECTOR_POWER_FIXTURE_REFS = MappingProxyType(
    {
        "connector.generic_peer_power_input_all_open_unanchored": MappingProxyType(
            {
                "fault_fixtures": (
                    (
                        "tests.test_connector_generic_power_input_all_open_unanchored."
                        "test_unanchored_generic_power_input_open_everywhere_is_an_opt_in_review_candidate"
                    ),
                    (
                        "tests.test_design_lint_mcp_parity_connector_generic_power_input_all_open_unanchored."
                        "test_unanchored_power_input_matches_between_cli_and_mcp"
                    ),
                    (
                        "tests.test_connector_generic_power_input_all_open_unanchored_native."
                        "test_native_unanchored_generic_power_input_fault_and_control_repeat"
                    ),
                ),
                "valid_control_fixtures": (
                    (
                        "tests.test_connector_generic_power_input_all_open_unanchored."
                        "test_ineligible_or_anchored_peer_groups_stay_quiet"
                    ),
                    (
                        "tests.test_connector_generic_power_input_all_open_unanchored_native."
                        "test_native_unanchored_generic_power_input_fault_and_control_repeat"
                    ),
                ),
                "metamorphic_fixtures": (
                    (
                        "tests.test_connector_generic_power_input_all_open_unanchored."
                        "test_evidence_is_stable_under_mapping_order"
                    ),
                    (
                        "tests.test_connector_generic_power_input_all_open_unanchored."
                        "test_source_matched_peer_groups_partition_the_unanchored_comparison"
                    ),
                    (
                        "tests.test_design_lint_determinism_connector_generic_power_input_all_open_unanchored."
                        "test_unanchored_peer_fault_and_control_are_hashseed_stable"
                    ),
                ),
            }
        ),
        "connector.generic_peer_power_output_all_open_unanchored": MappingProxyType(
            {
                "fault_fixtures": (
                    (
                        "tests.test_connector_generic_power_output_all_open_unanchored."
                        "test_unanchored_generic_power_output_open_everywhere_is_an_opt_in_review_candidate"
                    ),
                    (
                        "tests.test_design_lint_mcp_parity_connector_generic_power_output_all_open_unanchored."
                        "test_unanchored_power_output_matches_between_cli_and_mcp"
                    ),
                    (
                        "tests.test_connector_generic_power_output_all_open_unanchored_native."
                        "test_native_unanchored_generic_power_output_fault_and_control_repeat"
                    ),
                    (
                        "tests.test_verify_connector_generic_power_output_all_open_unanchored."
                        "test_unanchored_peer_open_is_visible_through_project_gates"
                    ),
                ),
                "valid_control_fixtures": (
                    (
                        "tests.test_connector_generic_power_output_all_open_unanchored."
                        "test_ineligible_or_anchored_peer_groups_stay_quiet"
                    ),
                    (
                        "tests.test_connector_generic_power_output_all_open_unanchored_native."
                        "test_native_unanchored_generic_power_output_fault_and_control_repeat"
                    ),
                    (
                        "tests.test_verify_connector_generic_power_output_all_open_unanchored."
                        "test_unanchored_peer_open_is_visible_through_project_gates"
                    ),
                ),
                "metamorphic_fixtures": (
                    (
                        "tests.test_connector_generic_power_output_all_open_unanchored."
                        "test_evidence_is_stable_under_mapping_order"
                    ),
                    (
                        "tests.test_connector_generic_power_output_all_open_unanchored."
                        "test_source_matched_peer_groups_partition_the_unanchored_comparison"
                    ),
                    (
                        "tests.test_design_lint_determinism_connector_generic_power_output_all_open_unanchored."
                        "test_unanchored_peer_fault_and_control_are_hashseed_stable"
                    ),
                ),
            }
        ),
        "connector.generic_peer_power_input_all_open": MappingProxyType(
            {
                "fault_fixtures": (
                    (
                        "tests.test_connector_generic_power_input_all_open."
                        "test_generic_power_input_open_everywhere_is_an_opt_in_review_candidate"
                    ),
                    (
                        "tests.test_design_lint_mcp_parity_connector_generic_power_input_all_open."
                        "test_generic_power_input_all_open_matches_between_cli_and_mcp"
                    ),
                    (
                        "tests.test_connector_generic_power_input_all_open_native."
                        "test_native_generic_power_input_fault_and_control_repeat"
                    ),
                    (
                        "tests.test_verify_connector_generic_power_input_all_open."
                        "test_anchored_generic_power_input_open_is_visible_when_project_opts_in"
                    ),
                ),
                "valid_control_fixtures": (
                    (
                        "tests.test_connector_generic_power_input_all_open."
                        "test_ineligible_or_connected_peer_groups_stay_quiet"
                    ),
                    (
                        "tests.test_connector_generic_power_input_all_open_native."
                        "test_native_generic_power_input_fault_and_control_repeat"
                    ),
                    (
                        "tests.test_verify_connector_generic_power_input_all_open."
                        "test_all_assigned_generic_power_input_peer_control_is_quiet"
                    ),
                ),
                "metamorphic_fixtures": (
                    (
                        "tests.test_connector_generic_power_input_all_open."
                        "test_evidence_and_fingerprint_are_stable_under_mapping_order"
                    ),
                    (
                        "tests.test_design_lint_determinism_connector_generic_power_input_all_open."
                        "test_generic_power_input_peer_fault_and_control_are_hashseed_stable"
                    ),
                ),
            }
        ),
        "connector.generic_peer_power_output_all_open": MappingProxyType(
            {
                "fault_fixtures": (
                    (
                        "tests.test_connector_generic_power_output_all_open."
                        "test_generic_power_output_open_everywhere_is_an_opt_in_review_candidate"
                    ),
                    (
                        "tests.test_design_lint_mcp_parity_connector_generic_power_output_all_open."
                        "test_generic_power_output_all_open_matches_between_cli_and_mcp"
                    ),
                    (
                        "tests.test_connector_generic_power_output_all_open_native."
                        "test_native_generic_power_output_fault_and_control_repeat"
                    ),
                    (
                        "tests.test_verify_connector_generic_power_output_all_open."
                        "test_anchored_generic_power_output_open_is_visible_when_project_opts_in"
                    ),
                ),
                "valid_control_fixtures": (
                    (
                        "tests.test_connector_generic_power_output_all_open."
                        "test_ineligible_or_connected_peer_groups_stay_quiet"
                    ),
                    (
                        "tests.test_connector_generic_power_output_all_open_native."
                        "test_native_generic_power_output_fault_and_control_repeat"
                    ),
                    (
                        "tests.test_verify_connector_generic_power_output_all_open."
                        "test_all_assigned_generic_power_output_peer_control_is_quiet"
                    ),
                ),
                "metamorphic_fixtures": (
                    (
                        "tests.test_connector_generic_power_output_all_open."
                        "test_evidence_and_fingerprint_are_stable_under_mapping_order"
                    ),
                    (
                        "tests.test_connector_generic_power_output_all_open."
                        "test_source_matched_peer_groups_partition_the_all_open_comparison"
                    ),
                    (
                        "tests.test_design_lint_determinism_connector_generic_power_output_all_open."
                        "test_generic_power_output_peer_fault_and_control_are_hashseed_stable"
                    ),
                ),
            }
        ),
        "connector.generic_peer_power_input_open_outlier": MappingProxyType(
            {
                "fault_fixtures": (
                    (
                        "tests.test_connector_generic_power_input_open_outlier."
                        "test_partial_open_generic_power_input_peers_are_reviewed_by_default"
                    ),
                    (
                        "tests.test_design_lint_mcp_parity_connector_generic_power_input_open_outlier."
                        "test_generic_power_input_open_outlier_matches_between_cli_and_mcp"
                    ),
                    (
                        "tests.test_connector_generic_power_input_open_outlier_native."
                        "test_native_generic_power_input_open_outlier_fault_and_control_repeat"
                    ),
                    (
                        "tests.test_verify_connector_generic_power_input_open_outlier."
                        "test_generic_power_input_open_is_visible_by_default_at_both_gates"
                    ),
                ),
                "valid_control_fixtures": (
                    (
                        "tests.test_connector_generic_power_input_open_outlier."
                        "test_partial_open_rule_rejects_incomplete_or_ambiguous_peer_evidence"
                    ),
                    (
                        "tests.test_connector_generic_power_input_open_outlier_native."
                        "test_native_generic_power_input_open_outlier_fault_and_control_repeat"
                    ),
                    (
                        "tests.test_verify_connector_generic_power_input_open_outlier."
                        "test_common_generic_power_input_assignment_is_quiet_at_both_gates"
                    ),
                ),
                "metamorphic_fixtures": (
                    (
                        "tests.test_connector_generic_power_input_open_outlier."
                        "test_candidate_evidence_is_stable_under_mapping_order"
                    ),
                    (
                        "tests.test_design_lint_determinism_connector_generic_power_input_open_outlier."
                        "test_generic_power_input_open_outlier_fault_and_control_are_hashseed_stable"
                    ),
                ),
            }
        ),
        "connector.generic_peer_power_output_open_outlier": MappingProxyType(
            {
                "fault_fixtures": (
                    (
                        "tests.test_connector_generic_power_output_open_outlier."
                        "test_partial_open_generic_power_output_peers_are_reviewed_by_default"
                    ),
                    (
                        "tests.test_design_lint_mcp_parity_connector_generic_power_output_open_outlier."
                        "test_generic_power_output_open_outlier_matches_between_cli_and_mcp"
                    ),
                    (
                        "tests.test_connector_generic_power_output_open_outlier_native."
                        "test_native_generic_power_output_open_outlier_fault_and_control_repeat"
                    ),
                    (
                        "tests.test_verify_connector_generic_power_output_open_outlier."
                        "test_generic_power_output_open_is_visible_by_default_at_both_gates"
                    ),
                ),
                "valid_control_fixtures": (
                    (
                        "tests.test_connector_generic_power_output_open_outlier."
                        "test_partial_open_rule_rejects_incomplete_or_ambiguous_peer_evidence"
                    ),
                    (
                        "tests.test_connector_generic_power_output_open_outlier_native."
                        "test_native_generic_power_output_open_outlier_fault_and_control_repeat"
                    ),
                    (
                        "tests.test_verify_connector_generic_power_output_open_outlier."
                        "test_common_generic_power_output_assignment_is_quiet_at_both_gates"
                    ),
                ),
                "metamorphic_fixtures": (
                    (
                        "tests.test_connector_generic_power_output_open_outlier."
                        "test_candidate_evidence_is_stable_under_mapping_order"
                    ),
                    (
                        "tests.test_design_lint_determinism_connector_generic_power_output_open_outlier."
                        "test_generic_power_output_open_outlier_fault_and_control_are_hashseed_stable"
                    ),
                ),
            }
        ),
    }
)
