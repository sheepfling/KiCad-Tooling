"""Focused power-rule selector examples kept outside the selector suite."""

POWER_RULE_NODE_CASES = (
    (
        "connector.generic_peer_power_input_all_open",
        "tests/test_connector_generic_power_input_all_open.py::test_generic_power_input_open_everywhere_is_an_opt_in_review_candidate",
    ),
    (
        "connector.generic_peer_power_output_all_open",
        "tests/test_connector_generic_power_output_all_open.py::test_generic_power_output_open_everywhere_is_an_opt_in_review_candidate",
    ),
    (
        "connector.generic_peer_power_output_all_open",
        "tests/test_connector_generic_power_output_all_open_native.py::test_native_generic_power_output_fault_and_control_repeat",
    ),
    (
        "connector.generic_peer_power_input_open_outlier",
        "tests/test_connector_generic_power_input_open_outlier.py::test_partial_open_generic_power_input_peers_emit_default_off_review_cue",
    ),
    (
        "connector.generic_peer_power_output_open_outlier",
        "tests/test_connector_generic_power_output_open_outlier.py::test_partial_open_generic_power_output_peers_emit_default_off_review_cue",
    ),
    (
        "net.numbered_power_rails",
        "tests/test_design_lint_numbered_power_rails.py::test_numbered_negative_voltage_rail_names_need_review",
    ),
    (
        "net.numbered_power_rails",
        "tests/test_numbered_negative_power_rail_native_fixture_lane.py::test_native_numbered_negative_power_rail_fault_and_control_are_source_bound_and_repeatable",
    ),
)
