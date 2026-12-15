"""Connector peer all-open project-gate marker cases."""

CONNECTOR_ALL_OPEN_GATE_MARKER_CASES = (
    (
        "test_verify_connector_generic_power_input_all_open.py",
        {"template_checkout", "design_lint", "connector_lint", "power_lint"},
    ),
    (
        "test_verify_connector_generic_power_output_all_open.py",
        {"template_checkout", "design_lint", "connector_lint", "power_lint"},
    ),
    (
        "test_verify_connector_generic_peer_pin_all_open.py",
        {"template_checkout", "design_lint", "connector_lint"},
    ),
    (
        "test_verify_connector_generic_peer_pin_all_open_unanchored.py",
        {"template_checkout", "design_lint", "connector_lint"},
    ),
)
