"""Focused selector cases for unanchored connector alias all-open review."""

from __future__ import annotations

CONNECTOR_UNANCHORED_ALL_OPEN_RULE_NODE_CASES = (
    (
        "connector.footprint_peer_pin_all_open_unanchored",
        "tests/test_connector_footprint_peer_unanchored_all_open.py::test_unanchored_all_open_alias_is_opt_in_review",
    ),
    (
        "connector.footprint_peer_pin_all_open_unanchored",
        "tests/test_design_lint_mcp_parity_connector_unanchored_all_open.py::test_unanchored_all_open_alias_review_matches_cli_and_mcp",
    ),
    (
        "connector.footprint_peer_pin_all_open_unanchored",
        "tests/test_connector_footprint_peer_unanchored_all_open_native_fixture_lane.py::test_native_alias_fault_and_anchored_control_repeat",
    ),
)
