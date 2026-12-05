"""Focused selector cases for fitted IC input-coverage configuration prompts."""

from __future__ import annotations

POWER_INPUT_COVERAGE_RULE_NODE_CASES = (
    (
        "power.ic_power_input_coverage_unconfigured",
        "tests/test_design_lint_power_input_coverage_review.py::test_missing_contract_prompts_for_each_fitted_ic_power_input",
    ),
    (
        "power.ic_power_input_coverage_unconfigured",
        "tests/test_design_lint_power_input_coverage_review.py::test_pending_or_disabled_coverage_prompts_with_source_identity",
    ),
    (
        "power.ic_power_input_coverage_unconfigured",
        "tests/test_design_lint_power_input_coverage_review.py::test_incomplete_native_inventory_prompts_for_review",
    ),
    (
        "power.ic_power_input_coverage_unconfigured",
        "tests/test_design_lint_power_input_coverage_review.py::test_required_input_or_supply_coverage_suppresses_configuration_prompt",
    ),
    (
        "power.ic_power_input_coverage_unconfigured",
        "tests/test_design_lint_power_input_coverage_review.py::test_explicit_not_applicable_and_dnp_controls_are_quiet",
    ),
    (
        "power.ic_power_input_coverage_unconfigured",
        "tests/test_design_lint_power_input_coverage_review.py::test_no_ic_power_inputs_means_no_configuration_prompt",
    ),
    (
        "power.ic_power_input_coverage_unconfigured",
        "tests/test_design_lint_power_input_coverage_review.py::test_findings_are_stable_under_component_and_pin_ordering",
    ),
    (
        "power.ic_power_input_coverage_unconfigured",
        "tests/test_design_lint_mcp_parity_power_input_coverage.py::test_power_input_coverage_configuration_review_matches_between_cli_and_mcp",
    ),
    (
        "power.ic_power_input_coverage_unconfigured",
        "tests/test_component_rating_native_fixture_lane.py::test_component_and_connector_rating_controls_export_repeatably",
    ),
    (
        "power.ic_power_input_coverage_unconfigured",
        "tests/test_design_lint_mcp_parity_power_input_coverage.py::test_project_can_turn_off_the_configuration_prompt",
    ),
)
