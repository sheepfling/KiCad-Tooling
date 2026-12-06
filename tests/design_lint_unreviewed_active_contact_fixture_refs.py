"""Catalog fault and control references for active connector pinout review."""

from __future__ import annotations

from types import MappingProxyType

from tests.design_lint_fixture_ref_support import _refs

UNREVIEWED_ACTIVE_CONTACT_FIXTURES = MappingProxyType(
    {
        "connector.unreviewed_active_contact_assignment": MappingProxyType(
            {
                "fault_fixtures": _refs(
                    "tests.test_connector_unreviewed_active_contact",
                    "test_assigned_named_active_contact_gets_source_bound_pinout_review",
                )
                + _refs(
                    "tests.test_design_lint_mcp_parity_unreviewed_active_contact",
                    "test_unreviewed_active_contact_prompt_matches_between_cli_and_mcp",
                )
                + _refs(
                    "tests.test_connector_unreviewed_active_contact_native",
                    "test_native_active_contact_fault_and_open_control_are_source_bound",
                ),
                "valid_control_fixtures": _refs(
                    "tests.test_connector_unreviewed_active_contact",
                    "test_supply_and_return_function_names_remain_with_specific_checks",
                )
                + _refs(
                    "tests.test_connector_unreviewed_active_contact",
                    "test_generic_out_of_scope_open_and_dnp_pins_are_controls",
                )
                + _refs(
                    "tests.test_connector_unreviewed_active_contact",
                    "test_complete_inventory_basis_and_current_native_digest_are_required",
                )
                + _refs(
                    "tests.test_connector_unreviewed_active_contact",
                    "test_explicit_not_applicable_disposition_suppresses_prompt",
                )
                + _refs(
                    "tests.test_connector_unreviewed_active_contact",
                    "test_stale_function_type_or_net_evidence_cannot_create_candidate",
                )
                + _refs(
                    "tests.test_design_lint_mcp_parity_unreviewed_active_contact",
                    "test_rule_off_keeps_connector_coverage_gap_visible",
                )
                + _refs(
                    "tests.test_connector_unreviewed_active_contact_native",
                    "test_native_active_contact_fault_and_open_control_are_source_bound",
                ),
                "metamorphic_fixtures": _refs(
                    "tests.test_connector_unreviewed_active_contact",
                    "test_candidate_order_is_stable_under_native_mapping_reordering",
                ),
            }
        )
    }
)
