"""Focused selectors for generic peer all-open connector lint."""

CONNECTOR_GENERIC_PEER_ALL_OPEN_RULE_NODE_CASES = (
    (
        "connector.generic_peer_pin_all_open",
        (
            "tests/test_verify_connector_generic_peer_pin_all_open.py::"
            "test_project_review_exposes_anchored_generic_all_open_peer[verify]"
        ),
    ),
    (
        "connector.generic_peer_pin_all_open",
        (
            "tests/test_verify_connector_generic_peer_pin_all_open.py::"
            "test_common_target_assignment_is_a_valid_project_gate_control[verify]"
        ),
    ),
    (
        "connector.generic_peer_pin_all_open",
        (
            "tests/test_verify_connector_generic_peer_pin_all_open.py::"
            "test_project_policy_controls_generic_all_open_peer_review[exact-ignore-verify]"
        ),
    ),
)
