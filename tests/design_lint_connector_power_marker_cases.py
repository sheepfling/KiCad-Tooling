"""Dedicated connector power-review suite marker declarations."""

CONNECTOR_POWER_UNANCHORED_MARKER_CASES = (
    (
        "test_connector_unconnected_named_power_input.py",
        {"design_lint", "connector_lint", "power_lint"},
    ),
    (
        "test_connector_unconnected_named_power_input_native.py",
        {"design_lint", "connector_lint", "power_lint"},
    ),
    (
        "test_design_lint_mcp_parity_unconnected_named_power_input.py",
        {"design_lint", "connector_lint", "power_lint", "parity_lint", "slow"},
    ),
    (
        "test_connector_generic_power_input_all_open_unanchored.py",
        {"design_lint", "connector_lint", "power_lint"},
    ),
    (
        "test_connector_generic_power_output_all_open_unanchored.py",
        {"design_lint", "connector_lint", "power_lint"},
    ),
    (
        "test_connector_generic_power_input_all_open_unanchored_native.py",
        {"design_lint", "connector_lint", "power_lint", "native_kicad", "slow"},
    ),
    (
        "test_connector_generic_power_output_all_open_unanchored_native.py",
        {"design_lint", "connector_lint", "power_lint", "native_kicad", "slow"},
    ),
    (
        "test_design_lint_mcp_parity_connector_generic_power_input_all_open_unanchored.py",
        {"design_lint", "connector_lint", "power_lint", "parity_lint", "slow"},
    ),
    (
        "test_design_lint_mcp_parity_connector_generic_power_output_all_open_unanchored.py",
        {"design_lint", "connector_lint", "power_lint", "parity_lint", "slow"},
    ),
    (
        "test_design_lint_determinism_connector_generic_power_input_all_open_unanchored.py",
        {"design_lint", "connector_lint", "power_lint", "slow"},
    ),
    (
        "test_design_lint_determinism_connector_generic_power_output_all_open_unanchored.py",
        {"design_lint", "connector_lint", "power_lint", "slow"},
    ),
    (
        "test_verify_connector_generic_power_output_all_open_unanchored.py",
        {"template_checkout", "design_lint", "connector_lint", "power_lint"},
    ),
)

CONNECTOR_POWER_OPEN_OUTLIER_MARKER_CASES = (
    (
        "test_connector_generic_power_input_open_outlier.py",
        {"design_lint", "connector_lint", "power_lint"},
    ),
    (
        "test_connector_generic_power_input_open_outlier_native.py",
        {"design_lint", "connector_lint", "power_lint", "native_kicad", "slow"},
    ),
    (
        "test_design_lint_mcp_parity_connector_generic_power_input_open_outlier.py",
        {"design_lint", "connector_lint", "power_lint", "parity_lint", "slow"},
    ),
    (
        "test_design_lint_determinism_connector_generic_power_input_open_outlier.py",
        {"design_lint", "connector_lint", "power_lint", "slow"},
    ),
    (
        "test_verify_connector_generic_power_input_open_outlier_unanchored.py",
        {"template_checkout", "design_lint", "connector_lint", "power_lint"},
    ),
    (
        "test_verify_connector_generic_power_input_open_outlier.py",
        {"template_checkout", "design_lint", "connector_lint", "power_lint"},
    ),
    (
        "test_connector_generic_power_output_open_outlier.py",
        {"design_lint", "connector_lint", "power_lint"},
    ),
    (
        "test_connector_generic_power_output_open_outlier_native.py",
        {"design_lint", "connector_lint", "power_lint", "native_kicad", "slow"},
    ),
    (
        "test_design_lint_mcp_parity_connector_generic_power_output_open_outlier.py",
        {"design_lint", "connector_lint", "power_lint", "parity_lint", "slow"},
    ),
    (
        "test_design_lint_determinism_connector_generic_power_output_open_outlier.py",
        {"design_lint", "connector_lint", "power_lint", "slow"},
    ),
    (
        "test_verify_connector_generic_power_output_open_outlier.py",
        {"template_checkout", "design_lint", "connector_lint", "power_lint"},
    ),
    (
        "test_verify_connector_footprint_named_power_output_unanchored_open.py",
        {"template_checkout", "design_lint", "connector_lint", "power_lint"},
    ),
)


CONNECTOR_POWER_ALL_OPEN_GATE_MARKER_CASES = (
    (
        "test_verify_connector_generic_power_input_all_open.py",
        {"template_checkout", "design_lint", "connector_lint", "power_lint"},
    ),
    (
        "test_verify_connector_generic_power_output_all_open.py",
        {"template_checkout", "design_lint", "connector_lint", "power_lint"},
    ),
)
