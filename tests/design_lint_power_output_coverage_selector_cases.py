"""Focused nodes for the fitted IC power-output coverage rule."""

from __future__ import annotations

POWER_OUTPUT_COVERAGE_RULE_NODE_CASES = (
    (
        "power.ic_power_output_coverage_unconfigured",
        "tests/test_design_lint_power_output_coverage_review.py::test_missing_contract_prompts_for_each_fitted_ic_power_output",
    ),
    (
        "power.ic_power_output_coverage_unconfigured",
        "tests/test_design_lint_power_output_coverage_review.py::test_pending_or_unconfigured_output_coverage_keeps_source_identity",
    ),
    (
        "power.ic_power_output_coverage_unconfigured",
        "tests/test_design_lint_power_output_coverage_review.py::test_output_coverage_requirement_suppresses_configuration_prompt",
    ),
    (
        "power.ic_power_output_coverage_unconfigured",
        "tests/test_design_lint_power_output_coverage_review.py::test_input_coverage_does_not_claim_output_source_dispositions",
    ),
    (
        "power.ic_power_output_coverage_unconfigured",
        "tests/test_design_lint_power_output_coverage_review.py::test_not_applicable_and_dnp_controls_are_quiet_for_their_scope",
    ),
    (
        "power.ic_power_output_coverage_unconfigured",
        "tests/test_design_lint_power_output_coverage_review.py::test_no_power_outputs_is_quiet_but_incomplete_inventory_stays_visible",
    ),
    (
        "power.ic_power_output_coverage_unconfigured",
        "tests/test_design_lint_power_output_coverage_review.py::test_findings_are_stable_under_component_and_pin_ordering",
    ),
    (
        "power.ic_power_output_coverage_unconfigured",
        "tests/test_design_lint_mcp_parity_power_output_coverage.py::test_power_output_coverage_configuration_review_matches_between_cli_and_mcp",
    ),
    (
        "power.ic_power_output_coverage_unconfigured",
        "tests/test_component_rating_native_fixture_lane.py::test_component_and_connector_rating_controls_export_repeatably",
    ),
    (
        "power.ic_power_output_coverage_unconfigured",
        "tests/test_design_lint_mcp_parity_power_output_coverage.py::test_project_can_turn_off_the_output_coverage_prompt",
    ),
)
