"""Focused catalog selector cases for unanchored connector peers."""

from __future__ import annotations

CONNECTOR_UNANCHORED_RULE_NODE_CASES = (
    (
        "connector.generic_peer_pin_all_open_unanchored",
        "tests/test_connector_peer_pin_all_open_unanchored.py::test_unanchored_all_open_generic_peer_is_an_opt_in_review",
    ),
    (
        "connector.generic_peer_pin_all_open_unanchored",
        "tests/test_design_lint_mcp_parity_connector_all_open.py::test_unanchored_all_open_peer_pin_lint_cli_mcp_parity",
    ),
    (
        "connector.generic_peer_pin_all_open_unanchored",
        "tests/test_connector_peer_pin_all_open_unanchored_native_fixture_lane.py::test_unanchored_peer_fault_and_control_repeat",
    ),
    (
        "connector.generic_peer_pin_all_open_unanchored",
        "tests/test_verify_connector_generic_peer_pin_all_open_unanchored.py::test_project_review_exposes_unanchored_generic_peer[verify]",
    ),
    (
        "connector.footprint_peer_pin_unanchored_open_outlier",
        "tests/test_verify_connector_footprint_peer_unanchored_open.py::test_unanchored_peer_open_is_visible_through_project_gates[fault-verify]",
    ),
)
