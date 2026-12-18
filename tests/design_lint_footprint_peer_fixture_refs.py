from types import MappingProxyType

"""CLI/MCP parity fixture references for footprint-alias peer rules."""

FOOTPRINT_PEER_PARITY_FIXTURES = MappingProxyType(
    {
        "connector.footprint_peer_unanchored_scope_coverage_missing": MappingProxyType(
            {
                "fault_fixtures": (
                    "tests.test_connector_peer_unanchored_coverage_parity.test_unanchored_partial_open_connector_coverage_matches_cli_and_mcp",
                ),
                "valid_control_fixtures": (
                    "tests.test_connector_peer_unanchored_coverage_parity.test_unanchored_partial_open_connector_coverage_matches_cli_and_mcp",
                ),
            }
        ),
        "connector.footprint_named_passive_assignment_divergence": MappingProxyType(
            {
                "fault_fixtures": (
                    "tests.test_connector_footprint_named_passive_divergence_parity.test_named_passive_divergence_matches_cli_and_mcp",
                ),
                "valid_control_fixtures": (
                    "tests.test_connector_footprint_named_passive_divergence_parity.test_named_passive_divergence_matches_cli_and_mcp",
                ),
            }
        ),
        "connector.footprint_named_passive_assignment_divergence_unanchored": MappingProxyType(
            {
                "fault_fixtures": (
                    "tests.test_connector_footprint_named_passive_unanchored_divergence.test_unanchored_passive_peer_split_is_default_off_and_reviewable",
                    "tests.test_connector_footprint_named_passive_unanchored_divergence_parity.test_unanchored_named_passive_divergence_matches_cli_and_mcp",
                    "tests.test_connector_footprint_named_passive_unanchored_divergence_native_fixture_lane.test_native_unanchored_passive_fault_control_are_repeatable",
                ),
                "valid_control_fixtures": (
                    "tests.test_connector_footprint_named_passive_unanchored_divergence.test_anchored_common_open_and_ineligible_passives_are_controls",
                    "tests.test_connector_footprint_named_passive_unanchored_divergence_parity.test_unanchored_named_passive_divergence_matches_cli_and_mcp",
                    "tests.test_connector_footprint_named_passive_unanchored_divergence_native_fixture_lane.test_native_unanchored_passive_fault_control_are_repeatable",
                ),
                "metamorphic_fixtures": (
                    "tests.test_connector_footprint_named_passive_unanchored_divergence.test_unanchored_passive_candidate_is_stable_under_mapping_order",
                ),
            }
        ),
        "connector.footprint_named_return_assignment_divergence": MappingProxyType(
            {
                "fault_fixtures": (
                    "tests.test_connector_footprint_named_return_divergence.test_named_return_split_across_footprint_peers_is_reviewed_by_default",
                    "tests.test_connector_footprint_named_return_divergence_parity.test_named_return_peer_divergence_matches_cli_and_mcp",
                    "tests.test_connector_footprint_named_return_divergence_native_fixture_lane.test_native_named_return_fault_control_are_repeatable",
                ),
                "valid_control_fixtures": (
                    "tests.test_connector_footprint_named_return_divergence.test_common_returns_and_ineligible_peer_splits_are_controls",
                    "tests.test_connector_footprint_named_return_divergence_parity.test_named_return_peer_divergence_matches_cli_and_mcp",
                    "tests.test_connector_footprint_named_return_divergence_native_fixture_lane.test_native_named_return_fault_control_are_repeatable",
                ),
                "metamorphic_fixtures": (
                    "tests.test_connector_footprint_named_return_divergence.test_named_return_split_evidence_is_stable_under_mapping_order",
                ),
            }
        ),
        "connector.footprint_named_power_output_assignment_divergence_unanchored": MappingProxyType(
            {
                "fault_fixtures": (
                    "tests.test_connector_footprint_named_power_output_unanchored_divergence.test_unanchored_named_power_output_split_is_default_off_review_candidate",
                    "tests.test_connector_footprint_named_power_output_unanchored_divergence.test_unanchored_named_power_output_candidate_obeys_policy_and_exact_ignore",
                    "tests.test_connector_footprint_named_power_output_unanchored_divergence_parity.test_unanchored_named_power_output_divergence_matches_cli_and_mcp",
                    "tests.test_connector_footprint_named_power_output_unanchored_divergence_native_fixture_lane.test_native_unanchored_named_power_output_fault_control_are_repeatable",
                ),
                "valid_control_fixtures": (
                    "tests.test_connector_footprint_named_power_output_unanchored_divergence.test_common_or_ineligible_power_output_assignments_are_controls",
                    "tests.test_connector_footprint_named_power_output_unanchored_divergence_parity.test_unanchored_named_power_output_divergence_matches_cli_and_mcp",
                    "tests.test_connector_footprint_named_power_output_unanchored_divergence_native_fixture_lane.test_native_unanchored_named_power_output_fault_control_are_repeatable",
                ),
                "metamorphic_fixtures": (
                    "tests.test_connector_footprint_named_power_output_unanchored_divergence.test_unanchored_named_power_output_finding_is_stable_under_mapping_order",
                ),
            }
        ),
        "connector.footprint_named_power_input_assignment_divergence_unanchored": MappingProxyType(
            {
                "fault_fixtures": (
                    "tests.test_connector_footprint_named_power_input_unanchored_divergence.test_unanchored_power_input_split_without_voltage_classification_is_reviewed",
                    "tests.test_connector_footprint_named_power_input_unanchored_divergence_parity.test_unanchored_named_power_input_divergence_matches_cli_and_mcp",
                    "tests.test_connector_footprint_named_power_input_unanchored_divergence_native_fixture_lane.test_native_unanchored_named_power_input_fault_control_are_repeatable",
                ),
                "valid_control_fixtures": (
                    "tests.test_connector_footprint_named_power_input_unanchored_divergence.test_voltage_specific_and_anchored_power_input_cases_remain_with_existing_rules",
                    "tests.test_connector_footprint_named_power_input_unanchored_divergence.test_common_or_ineligible_unanchored_power_inputs_are_controls",
                    "tests.test_connector_footprint_named_power_input_unanchored_divergence_parity.test_unanchored_named_power_input_divergence_matches_cli_and_mcp",
                    "tests.test_connector_footprint_named_power_input_unanchored_divergence_native_fixture_lane.test_native_unanchored_named_power_input_fault_control_are_repeatable",
                ),
                "metamorphic_fixtures": (
                    "tests.test_connector_footprint_named_power_input_unanchored_divergence.test_unanchored_power_input_finding_is_stable_under_mapping_order",
                ),
            }
        ),
        "connector.footprint_named_signal_assignment_divergence_unanchored": MappingProxyType(
            {
                "fault_fixtures": (
                    "tests.test_connector_footprint_named_signal_unanchored_divergence.test_unanchored_named_signal_splits_are_opt_in_review_candidates",
                    "tests.test_connector_footprint_named_signal_unanchored_divergence.test_explicit_native_signal_types_are_supported",
                    "tests.test_connector_footprint_named_signal_unanchored_divergence.test_unanchored_named_signal_candidates_obey_policy_and_exact_ignore",
                    "tests.test_connector_footprint_named_signal_unanchored_divergence_parity.test_unanchored_named_signal_divergence_matches_cli_and_mcp",
                    "tests.test_connector_footprint_named_signal_unanchored_divergence_native_fixture_lane.test_native_unanchored_named_signal_fault_control_are_repeatable",
                ),
                "valid_control_fixtures": (
                    "tests.test_connector_footprint_named_signal_unanchored_divergence.test_anchored_common_or_ineligible_signal_assignments_are_controls",
                    "tests.test_connector_footprint_named_signal_unanchored_divergence_parity.test_unanchored_named_signal_divergence_matches_cli_and_mcp",
                    "tests.test_connector_footprint_named_signal_unanchored_divergence_native_fixture_lane.test_native_unanchored_named_signal_fault_control_are_repeatable",
                ),
                "metamorphic_fixtures": (
                    "tests.test_connector_footprint_named_signal_unanchored_divergence.test_unanchored_named_signal_candidate_is_stable_under_mapping_order",
                ),
            }
        ),
        "connector.footprint_named_power_input_open_outlier_unanchored": MappingProxyType(
            {
                "fault_fixtures": (
                    "tests.test_connector_footprint_named_power_input_unanchored_open.test_unanchored_named_power_input_open_is_reviewed_by_default",
                    "tests.test_verify_connector_named_power_input_open.test_unanchored_named_power_input_open_is_visible_by_default_at_both_gates",
                    "tests.test_verify_connector_named_power_input_open.test_named_power_input_peer_policy_is_respected_at_both_gates",
                    "tests.test_connector_footprint_named_power_input_unanchored_open_parity.test_unanchored_named_power_input_open_matches_cli_and_mcp",
                    "tests.test_connector_footprint_named_power_input_unanchored_open_native_fixture_lane.test_native_unanchored_named_power_input_open_fault_control_repeatably",
                ),
                "valid_control_fixtures": (
                    "tests.test_connector_footprint_named_power_input_unanchored_open.test_anchored_or_ineligible_power_input_opens_are_controls",
                    "tests.test_verify_connector_named_power_input_open.test_common_power_input_control_is_quiet",
                    "tests.test_connector_footprint_named_power_input_unanchored_open_parity.test_unanchored_named_power_input_open_matches_cli_and_mcp",
                    "tests.test_connector_footprint_named_power_input_unanchored_open_native_fixture_lane.test_native_unanchored_named_power_input_open_fault_control_repeatably",
                ),
                "metamorphic_fixtures": (
                    "tests.test_connector_footprint_named_power_input_unanchored_open.test_unanchored_named_power_input_open_is_stable_under_mapping_order",
                ),
            }
        ),
        "connector.footprint_named_power_output_open_outlier_unanchored": MappingProxyType(
            {
                "fault_fixtures": (
                    "tests.test_connector_footprint_named_power_output_unanchored_open.test_unanchored_named_power_output_open_is_reviewed_by_default",
                    "tests.test_verify_connector_footprint_named_power_output_unanchored_open.test_named_power_output_open_is_visible_by_default_at_both_gates",
                    "tests.test_connector_footprint_named_power_output_unanchored_open_parity.test_unanchored_named_power_output_open_matches_cli_and_mcp",
                    "tests.test_connector_footprint_named_power_output_unanchored_open_native_fixture_lane.test_native_unanchored_named_power_output_open_fault_control_repeatably",
                ),
                "valid_control_fixtures": (
                    "tests.test_connector_footprint_named_power_output_unanchored_open.test_anchored_or_ineligible_power_output_opens_are_controls",
                    "tests.test_verify_connector_footprint_named_power_output_unanchored_open.test_common_named_power_output_assignment_is_quiet_at_both_gates",
                    "tests.test_connector_footprint_named_power_output_unanchored_open_parity.test_unanchored_named_power_output_open_matches_cli_and_mcp",
                    "tests.test_connector_footprint_named_power_output_unanchored_open_native_fixture_lane.test_native_unanchored_named_power_output_open_fault_control_repeatably",
                ),
                "metamorphic_fixtures": (
                    "tests.test_connector_footprint_named_power_output_unanchored_open.test_unanchored_named_power_output_open_is_stable_under_mapping_order",
                ),
            }
        ),
        "connector.footprint_named_signal_open_outlier_unanchored": MappingProxyType(
            {
                "fault_fixtures": (
                    "tests.test_connector_footprint_named_signal_unanchored_open.test_unanchored_named_signal_open_is_opt_in_review_candidate",
                    "tests.test_connector_footprint_named_signal_unanchored_open.test_explicit_native_signal_electrical_types_are_supported",
                    "tests.test_connector_footprint_named_signal_unanchored_open_parity.test_unanchored_named_signal_open_matches_cli_and_mcp",
                    "tests.test_connector_footprint_named_signal_unanchored_open_native_fixture_lane.test_native_unanchored_named_signal_open_fault_control_repeatably",
                ),
                "valid_control_fixtures": (
                    "tests.test_connector_footprint_named_signal_unanchored_open.test_anchored_all_open_and_ineligible_signal_opens_are_controls",
                    "tests.test_connector_footprint_named_signal_unanchored_open_parity.test_unanchored_named_signal_open_matches_cli_and_mcp",
                    "tests.test_connector_footprint_named_signal_unanchored_open_native_fixture_lane.test_native_unanchored_named_signal_open_fault_control_repeatably",
                ),
                "metamorphic_fixtures": (
                    "tests.test_connector_footprint_named_signal_unanchored_open.test_unanchored_named_signal_open_is_stable_under_mapping_order",
                ),
            }
        ),
        "connector.footprint_named_power_input_all_open": MappingProxyType(
            {
                "fault_fixtures": (
                    "tests.test_connector_footprint_peer_parity.test_footprint_alias_review_matches_cli_and_mcp",
                ),
                "valid_control_fixtures": (
                    "tests.test_connector_footprint_peer_parity.test_footprint_alias_review_matches_cli_and_mcp",
                ),
            }
        ),
        "connector.footprint_named_power_output_all_open": MappingProxyType(
            {
                "fault_fixtures": (
                    "tests.test_connector_footprint_peer_parity.test_footprint_alias_review_matches_cli_and_mcp",
                ),
                "valid_control_fixtures": (
                    "tests.test_connector_footprint_peer_parity.test_footprint_alias_review_matches_cli_and_mcp",
                ),
            }
        ),
        "connector.footprint_named_signal_all_open": MappingProxyType(
            {
                "fault_fixtures": (
                    "tests.test_connector_footprint_named_signal_all_open.test_named_signal_open_on_every_alias_is_reviewed_with_common_anchor",
                    "tests.test_connector_footprint_peer_parity.test_footprint_alias_review_matches_cli_and_mcp",
                ),
                "valid_control_fixtures": (
                    "tests.test_connector_footprint_named_signal_all_open.test_unanchored_and_ineligible_contacts_do_not_become_findings",
                    "tests.test_connector_footprint_peer_parity.test_footprint_alias_review_matches_cli_and_mcp",
                ),
            }
        ),
        "connector.footprint_named_signal_all_open_unanchored": MappingProxyType(
            {
                "fault_fixtures": (
                    "tests.test_connector_footprint_named_signal_all_open_unanchored.test_unanchored_named_signal_all_open_is_default_off_review_candidate",
                    "tests.test_connector_footprint_all_open_candidate_evidence.test_unanchored_named_signal_all_open_retains_exact_peer_scan",
                    "tests.test_connector_footprint_named_signal_all_open_native_fixture_lane.test_native_unanchored_named_signal_all_open_fault_control_repeatably",
                ),
                "valid_control_fixtures": (
                    "tests.test_connector_footprint_named_signal_all_open_unanchored.test_anchored_assigned_or_ineligible_signals_are_controls",
                    "tests.test_design_lint_mcp_parity_named_signal_unanchored_all_open.test_unanchored_named_signal_all_open_matches_cli_and_mcp",
                    "tests.test_connector_footprint_named_signal_all_open_native_fixture_lane.test_native_unanchored_named_signal_all_open_fault_control_repeatably",
                ),
            }
        ),
        "connector.footprint_named_signal_mode_dependent_open_outlier": MappingProxyType(
            {
                "fault_fixtures": (
                    "tests.test_connector_footprint_named_signal_mode_dependent_open.test_mode_dependent_signal_open_on_one_alias_is_reviewed",
                    "tests.test_connector_footprint_peer_parity.test_footprint_alias_review_matches_cli_and_mcp",
                ),
                "valid_control_fixtures": (
                    "tests.test_connector_footprint_named_signal_mode_dependent_open.test_common_unanchored_and_ineligible_contacts_are_not_mode_dependent_findings",
                    "tests.test_connector_footprint_peer_parity.test_footprint_alias_review_matches_cli_and_mcp",
                ),
            }
        ),
        "connector.footprint_named_passive_open_outlier": MappingProxyType(
            {
                "fault_fixtures": (
                    "tests.test_connector_footprint_named_passive_open.test_named_passive_contact_open_on_one_alias_is_reviewed",
                    "tests.test_connector_footprint_peer_parity.test_footprint_alias_review_matches_cli_and_mcp",
                    "tests.test_connector_footprint_named_passive_open_native_fixture_lane.test_named_passive_validator_checks_fault_and_control",
                    "tests.test_connector_footprint_named_passive_open_native_fixture_lane.test_native_named_passive_open_fault_control_repeatable",
                ),
                "valid_control_fixtures": (
                    "tests.test_connector_footprint_named_passive_open.test_unanchored_and_ineligible_passive_contacts_are_not_findings",
                    "tests.test_connector_footprint_peer_parity.test_footprint_alias_review_matches_cli_and_mcp",
                    "tests.test_connector_footprint_named_passive_open_native_fixture_lane.test_named_passive_validator_checks_fault_and_control",
                    "tests.test_connector_footprint_named_passive_open_native_fixture_lane.test_native_named_passive_open_fault_control_repeatable",
                ),
                "metamorphic_fixtures": (
                    "tests.test_connector_footprint_named_passive_open.test_named_passive_open_finding_is_stable_under_mapping_order",
                ),
            }
        ),
        "connector.footprint_named_return_open_outlier": MappingProxyType(
            {
                "fault_fixtures": (
                    "tests.test_connector_footprint_named_return_open.test_named_return_contact_open_on_one_alias_is_reviewed",
                    "tests.test_verify_connector_named_return_open.test_named_return_open_is_visible_through_both_project_gates",
                    "tests.test_verify_connector_named_return_open.test_return_peer_policy_is_respected_at_both_project_gates",
                    "tests.test_connector_footprint_peer_parity.test_footprint_alias_review_matches_cli_and_mcp",
                    "tests.test_connector_footprint_named_return_open_native_fixture_lane.test_named_return_validator_checks_fault_and_control",
                    "tests.test_connector_footprint_named_return_open_native_fixture_lane.test_native_named_return_open_fault_control_repeatable",
                ),
                "valid_control_fixtures": (
                    "tests.test_connector_footprint_named_return_open.test_unanchored_and_ineligible_return_contacts_are_not_findings",
                    "tests.test_verify_connector_named_return_open.test_connected_return_control_is_quiet_while_coverage_stays_open",
                    "tests.test_connector_footprint_peer_parity.test_footprint_alias_review_matches_cli_and_mcp",
                    "tests.test_connector_footprint_named_return_open_native_fixture_lane.test_named_return_validator_checks_fault_and_control",
                    "tests.test_connector_footprint_named_return_open_native_fixture_lane.test_native_named_return_open_fault_control_repeatable",
                ),
                "metamorphic_fixtures": (
                    "tests.test_connector_footprint_named_return_open.test_named_return_open_finding_is_stable_under_mapping_order",
                ),
            }
        ),
        "connector.footprint_named_return_open_outlier_unanchored": MappingProxyType(
            {
                "fault_fixtures": (
                    "tests.test_connector_footprint_named_return_unanchored_open.test_unanchored_return_contact_open_on_one_alias_is_reviewed",
                    "tests.test_verify_connector_named_return_unanchored_open.test_named_return_open_is_visible_through_both_project_gates",
                    "tests.test_connector_footprint_named_return_unanchored_open_native_fixture_lane.test_named_return_unanchored_validator_checks_fault_and_control",
                    "tests.test_connector_footprint_named_return_unanchored_open_native_fixture_lane.test_native_named_return_unanchored_open_fault_control_repeatable",
                ),
                "valid_control_fixtures": (
                    "tests.test_connector_footprint_named_return_unanchored_open.test_unanchored_and_ineligible_return_contacts_are_not_findings",
                    "tests.test_verify_connector_named_return_unanchored_open.test_connected_return_control_is_quiet_while_coverage_stays_open",
                    "tests.test_connector_footprint_named_return_unanchored_open_native_fixture_lane.test_named_return_unanchored_validator_checks_fault_and_control",
                    "tests.test_connector_footprint_named_return_unanchored_open_native_fixture_lane.test_native_named_return_unanchored_open_fault_control_repeatable",
                ),
                "metamorphic_fixtures": (
                    "tests.test_connector_footprint_named_return_unanchored_open.test_named_return_unanchored_open_finding_is_stable_under_mapping_order",
                ),
            }
        ),
    }
)
