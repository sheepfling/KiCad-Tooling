"""Catalog fixture references for unanchored connector peer review."""

from __future__ import annotations

from types import MappingProxyType


def _refs(owner: str, *tests: str) -> tuple[str, ...]:
    return tuple(f"{owner}.{name}" for name in tests)


CONNECTOR_UNANCHORED_PARITY_FIXTURES = MappingProxyType(
    {
        "connector.footprint_peer_pin_all_open_unanchored": MappingProxyType(
            {
                "fault_fixtures": (
                    (
                        "tests.test_connector_footprint_peer_unanchored_all_open."
                        "test_unanchored_all_open_alias_is_opt_in_review"
                    ),
                    (
                        "tests.test_design_lint_mcp_parity_connector_unanchored_all_open."
                        "test_unanchored_all_open_alias_review_matches_cli_and_mcp"
                    ),
                ),
                "valid_control_fixtures": (
                    (
                        "tests.test_connector_footprint_peer_unanchored_all_open."
                        "test_unanchored_all_open_alias_skips_assigned_and_ineligible_controls"
                    ),
                    (
                        "tests.test_design_lint_mcp_parity_connector_unanchored_all_open."
                        "test_unanchored_all_open_alias_review_matches_cli_and_mcp"
                    ),
                ),
                "metamorphic_fixtures": (
                    (
                        "tests.test_connector_footprint_peer_unanchored_all_open."
                        "test_unanchored_all_open_alias_is_stable_under_mapping_order"
                    ),
                ),
            }
        ),
        "connector.generic_peer_pin_all_open_unanchored": MappingProxyType(
            {
                "fault_fixtures": _refs(
                    "tests.test_connector_peer_pin_all_open_unanchored",
                    "test_unanchored_all_open_generic_peer_is_an_opt_in_review",
                )
                + _refs(
                    "tests.test_verify_connector_generic_peer_pin_all_open_unanchored",
                    "test_project_review_exposes_unanchored_generic_peer",
                )
                + _refs(
                    "tests.test_design_lint_mcp_parity_connector_all_open",
                    "test_unanchored_all_open_peer_pin_lint_cli_mcp_parity",
                )
                + _refs(
                    "tests.test_connector_peer_pin_all_open_unanchored_native_fixture_lane",
                    "test_unanchored_peer_fault_and_control_repeat",
                ),
                "valid_control_fixtures": (
                    *_refs(
                        "tests.test_connector_peer_pin_all_open_unanchored",
                        "test_shared_anchor_is_left_to_the_existing_all_open_rule",
                        "test_assigned_target_pin_is_a_valid_control",
                        "test_distinct_reviewed_peer_groups_are_not_compared",
                        "test_population_and_metadata_controls_stay_quiet",
                    ),
                    *_refs(
                        "tests.test_verify_connector_generic_peer_pin_all_open_unanchored",
                        "test_assigned_target_is_a_valid_project_gate_control",
                    ),
                    *_refs(
                        "tests.test_design_lint_mcp_parity_connector_all_open",
                        "test_unanchored_all_open_peer_pin_lint_cli_mcp_parity",
                    ),
                    *_refs(
                        "tests.test_connector_peer_pin_all_open_unanchored_native_fixture_lane",
                        "test_unanchored_peer_fault_and_control_repeat",
                    ),
                ),
                "metamorphic_fixtures": _refs(
                    "tests.test_connector_peer_pin_all_open_unanchored",
                    "test_candidate_order_and_fingerprint_ignore_input_mapping_order",
                ),
            }
        ),
    }
)
