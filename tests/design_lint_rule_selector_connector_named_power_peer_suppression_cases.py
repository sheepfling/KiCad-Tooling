"""Catalogued selector cases for duplicate named-power peer suppression."""

NAMED_POWER_PEER_SUPPRESSION_RULE_NODE_CASES = (
    (
        "connector.footprint_named_power_input_all_open",
        (
            "tests/test_connector_named_power_peer_duplicate_suppression.py::"
            "test_all_open_peer_finding_replaces_duplicate_single_pin_prompts"
        ),
    ),
    (
        "connector.footprint_named_power_input_open_outlier",
        (
            "tests/test_connector_named_power_peer_duplicate_suppression.py::"
            "test_peer_open_pin_finding_replaces_duplicate_single_pin_prompt"
        ),
    ),
    (
        "connector.unconnected_named_power_input",
        (
            "tests/test_connector_named_power_peer_duplicate_suppression.py::"
            "test_single_pin_prompt_remains_when_peer_evidence_is_ineligible"
        ),
    ),
)
