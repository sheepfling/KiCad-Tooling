"""CLI/MCP reachability records for connector power-input pinout coverage."""

from __future__ import annotations

from types import MappingProxyType

from tests.design_lint_fixture_ref_support import _refs

CONNECTOR_UNREVIEWED_POWER_INPUT_PARITY_FIXTURES = MappingProxyType(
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
        )
    }
)
