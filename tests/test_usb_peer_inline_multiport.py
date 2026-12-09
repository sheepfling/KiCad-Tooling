"""Multiport USB peer coverage through independently mapped inline arrays."""

from __future__ import annotations

import pytest

from tests.usb_peer_inline_path_support import usb_multiport_inline_peer_case
from tests.usb_peer_reference_support import PATH_RULE_ID, RULE_ID, lint_report

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def test_each_multiport_inline_map_covers_its_split_reference_path() -> None:
    observed, path_map = usb_multiport_inline_peer_case()

    report = lint_report(observed, path_map=path_map)

    assert not any(
        item.rule_id in {RULE_ID, PATH_RULE_ID, "bus.usb_unmapped_multi_pin_topology"}
        for item in report.findings
    )
    coverage = report.usb_peer_reference_coverage
    assert coverage is not None
    assert coverage.supported_data_path_count == 3
    assert tuple(item.reference_disposition for item in coverage.path_entries) == (
        "MAP_COVERED_SEPARATE_REFERENCE",
        "MAP_COVERED_SEPARATE_REFERENCE",
        "MAP_COVERED_SEPARATE_REFERENCE",
    )


def test_stale_inline_identity_reopens_only_its_port_map() -> None:
    observed, path_map = usb_multiport_inline_peer_case(stale_port=2)

    report = lint_report(observed, path_map=path_map)

    mismatches = tuple(item for item in report.findings if item.rule_id == PATH_RULE_ID)
    assert mismatches
    assert {item.evidence["interface"] for item in mismatches} == {("usb-port-2",)}
    assert any("U3 footprint" in issue for item in mismatches for issue in item.evidence["issues"])
    coverage = report.usb_peer_reference_coverage
    assert coverage is not None
    assert coverage.supported_data_path_count == 2
    assert tuple(item.connector_reference for item in coverage.path_entries) == ("J1", "J3")
    assert tuple(item.reference_disposition for item in coverage.path_entries) == (
        "MAP_COVERED_SEPARATE_REFERENCE",
        "MAP_COVERED_SEPARATE_REFERENCE",
    )
    assert not any(
        item.rule_id == RULE_ID and item.subject.startswith(("J1 /", "J3 /"))
        for item in report.findings
    )
