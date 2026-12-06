"""CLI/MCP and valid-control references for unreviewed return pinout coverage."""

from __future__ import annotations

from types import MappingProxyType

from tests.design_lint_fixture_ref_support import _refs

CONNECTOR_UNREVIEWED_RETURN_PARITY_FIXTURES = MappingProxyType(
    {
        "connector.unreviewed_passive_return_assignment": MappingProxyType(
            {
                "fault_fixtures": _refs(
                    "tests.test_connector_unreviewed_passive_return",
                    "test_assigned_passive_returns_prompt_for_pinout_review_without_joining_domains",
                )
                + _refs(
                    "tests.test_design_lint_mcp_parity_unreviewed_passive_return",
                    "test_unreviewed_passive_return_prompt_matches_between_cli_and_mcp",
                ),
                "valid_control_fixtures": _refs(
                    "tests.test_connector_unreviewed_passive_return",
                    "test_open_shield_supply_signal_directional_and_dnp_cases_stay_quiet",
                )
                + _refs(
                    "tests.test_connector_unreviewed_passive_return",
                    "test_explicit_not_applicable_disposition_accounts_for_connector",
                )
                + _refs(
                    "tests.test_connector_unreviewed_passive_return",
                    "test_authored_return_pin_maps_can_preserve_separate_domains",
                )
                + _refs(
                    "tests.test_design_lint_mcp_parity_unreviewed_passive_return",
                    "test_rule_off_does_not_complete_connector_inventory_coverage",
                ),
                "metamorphic_fixtures": _refs(
                    "tests.test_connector_unreviewed_passive_return",
                    "test_candidate_order_does_not_depend_on_netlist_mapping_order",
                ),
            }
        )
    }
)
