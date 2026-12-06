"""CLI/MCP reachability records for connector power-pinout coverage."""

from __future__ import annotations

from types import MappingProxyType

from tests.design_lint_fixture_ref_support import _refs

CONNECTOR_UNREVIEWED_POWER_PARITY_FIXTURES = MappingProxyType(
    {
        "connector.unreviewed_power_input_assignment": MappingProxyType(
            {
                "fault_fixtures": _refs(
                    "tests.test_design_lint_mcp_parity_unreviewed_power_input",
                    "test_unreviewed_assigned_power_input_review_matches_between_cli_and_mcp",
                ),
                "valid_control_fixtures": _refs(
                    "tests.test_design_lint_mcp_parity_unreviewed_power_input",
                    "test_project_can_turn_off_unreviewed_power_input_prompt_without_losing_coverage_gap",
                ),
            }
        ),
        "connector.unreviewed_power_output_assignment": MappingProxyType(
            {
                "fault_fixtures": _refs(
                    "tests.test_design_lint_mcp_parity_unreviewed_power_output",
                    "test_unreviewed_assigned_power_output_review_matches_between_cli_and_mcp",
                ),
                "valid_control_fixtures": _refs(
                    "tests.test_design_lint_mcp_parity_unreviewed_power_output",
                    "test_project_can_turn_off_output_prompt_without_losing_connector_coverage_gap",
                ),
            }
        ),
        "connector.unreviewed_passive_supply_assignment": MappingProxyType(
            {
                "fault_fixtures": _refs(
                    "tests.test_connector_unreviewed_passive_supply",
                    "test_assigned_passive_named_supply_contacts_need_pinout_review",
                )
                + _refs(
                    "tests.test_design_lint_mcp_parity_unreviewed_passive_supply",
                    "test_unreviewed_passive_supply_prompt_matches_between_cli_and_mcp",
                ),
                "valid_control_fixtures": _refs(
                    "tests.test_connector_unreviewed_passive_supply",
                    "test_open_qualified_return_signal_dnp_and_directional_contacts_are_controls",
                )
                + _refs(
                    "tests.test_connector_unreviewed_passive_supply",
                    "test_explicit_connector_not_applicable_disposition_suppresses_prompt",
                )
                + _refs(
                    "tests.test_design_lint_mcp_parity_unreviewed_passive_supply",
                    "test_project_can_turn_off_passive_supply_prompt_without_losing_coverage_gap",
                ),
            }
        ),
    }
)
