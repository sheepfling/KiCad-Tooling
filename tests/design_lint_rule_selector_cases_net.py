"""Focused design-lint selector cases for the net theme."""

from __future__ import annotations

NET_RULE_NODE_CASES = (
    (
        "net.connector_capacitor_only_no_dc_anchor",
        "tests/test_design_lint_dc_reference.py::test_connector_capacitor_only_net_requests_dc_reference_review",
    ),
    (
        "net.numbered_returns",
        "tests/test_numbered_interface_returns.py::test_usb_and_serial_port_returns_are_grouped_by_protocol_stem",
    ),
    (
        "net.numbered_returns",
        "tests/test_protocol_return_name_groups.py::test_compact_can_i2c_and_spi_return_families_are_reviewed_separately",
    ),
    (
        "net.numbered_returns",
        "tests/test_protocol_return_name_groups.py::test_generic_numbered_identifier_prefixes_are_reviewed",
    ),
    (
        "net.numbered_returns",
        "tests/test_protocol_return_name_groups.py::test_delimited_ascii_identifier_prefixes_are_reviewed",
    ),
)
