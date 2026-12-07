"""Focused selector cases for protocol signals with source-bound COM evidence."""

from __future__ import annotations

PROTOCOL_COM_CONTEXT_RULE_NODE_CASES = (
    (
        "bus.i2c_signal_on_named_rail",
        "tests/test_i2c_signal_named_rail.py::test_exact_global_com_context_reviews_i2c_signal_and_rejects_stale_context",
    ),
    (
        "bus.i2c_signal_on_named_rail",
        "tests/test_design_lint_mcp_parity_i2c.py::test_i2c_com_power_symbol_cli_mcp_parity",
    ),
    (
        "bus.i2c_signal_on_named_rail",
        "tests/test_i2c_signal_label_native_fixture_lane.py::test_native_i2c_com_global_power_symbol_fault_and_control_repeat",
    ),
    (
        "bus.spi_signal_on_named_rail",
        "tests/test_spi_signal_named_rail.py::test_neutral_labels_and_unsupported_spi_functions_are_quiet",
    ),
    (
        "bus.spi_signal_on_named_rail",
        "tests/test_spi_signal_named_rail.py::test_exact_global_com_context_reviews_spi_signal_and_rejects_stale_context",
    ),
    (
        "bus.spi_signal_on_named_rail",
        "tests/test_design_lint_mcp_parity_spi.py::test_spi_com_power_symbol_cli_mcp_parity",
    ),
    (
        "bus.spi_signal_on_named_rail",
        "tests/test_spi_signal_named_rail_native_fixture_lane.py::test_native_spi_com_global_power_symbol_fault_and_control_repeat",
    ),
    (
        "bus.can_signal_on_named_rail",
        "tests/test_can_signal_named_rail.py::test_neutral_labels_and_unsupported_functions_are_quiet",
    ),
    (
        "bus.can_signal_on_named_rail",
        "tests/test_can_signal_named_rail.py::test_exact_global_com_context_reviews_can_signal_and_rejects_stale_context",
    ),
    (
        "bus.can_signal_on_named_rail",
        "tests/test_design_lint_mcp_parity_can_module_named_rail.py::test_can_com_power_symbol_cli_mcp_parity",
    ),
    (
        "bus.can_signal_on_named_rail",
        "tests/test_can_signal_named_rail_native_fixture_lane.py::test_native_can_com_global_power_symbol_fault_and_control_repeat",
    ),
)
