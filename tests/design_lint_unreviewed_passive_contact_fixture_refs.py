"""Catalog fault and control references for passive connector contact review."""

from __future__ import annotations

from types import MappingProxyType

from tests.design_lint_fixture_ref_support import _refs

UNREVIEWED_PASSIVE_CONTACT_FIXTURES = MappingProxyType(
    {
        "connector.unreviewed_passive_contact_assignment": MappingProxyType(
            {
                "fault_fixtures": _refs(
                    "tests.test_connector_unreviewed_passive_contact",
                    "test_assigned_named_passive_contact_gets_individual_pinout_review",
                )
                + _refs(
                    "tests.test_connector_unreviewed_passive_contact",
                    "test_qualified_supply_like_name_gets_a_neutral_contact_prompt",
                )
                + _refs(
                    "tests.test_design_lint_mcp_parity_unreviewed_passive_contact",
                    "test_unreviewed_passive_contact_prompt_matches_between_cli_and_mcp",
                )
                + _refs(
                    "tests.test_connector_unreviewed_passive_contact_native",
                    "test_native_passive_contact_fault_and_open_control_are_source_bound",
                ),
                "valid_control_fixtures": _refs(
                    "tests.test_connector_unreviewed_passive_contact",
                    "test_power_and_return_function_categories_stay_with_their_rules",
                )
                + _refs(
                    "tests.test_connector_unreviewed_passive_contact",
                    "test_generic_nonpassive_open_and_dnp_contacts_are_controls",
                )
                + _refs(
                    "tests.test_connector_unreviewed_passive_contact",
                    "test_inventory_basis_and_netlist_digest_are_required",
                )
                + _refs(
                    "tests.test_connector_unreviewed_passive_contact",
                    "test_explicit_not_applicable_connector_review_suppresses_prompt",
                )
                + _refs(
                    "tests.test_connector_unreviewed_passive_contact",
                    "test_stale_function_type_or_net_evidence_cannot_create_candidate",
                )
                + _refs(
                    "tests.test_design_lint_mcp_parity_unreviewed_passive_contact",
                    "test_rule_off_keeps_connector_coverage_gap_visible",
                )
                + _refs(
                    "tests.test_connector_unreviewed_passive_contact_native",
                    "test_native_passive_contact_fault_and_open_control_are_source_bound",
                ),
                "metamorphic_fixtures": _refs(
                    "tests.test_connector_unreviewed_passive_contact",
                    "test_candidate_order_is_stable_under_native_mapping_reordering",
                ),
            }
        )
    }
)
