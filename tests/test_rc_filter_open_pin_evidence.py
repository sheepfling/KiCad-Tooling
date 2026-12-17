"""Explicit native open pins cannot establish RC connections."""

import pytest

from kicad_tooling.hwrepo.rc_filters import scan_rc_filter_map
from tests.test_rc_filters import rc_filter_map, rc_filter_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id="filter.rc_corner_mismatch"),
]


def test_open_pin_cannot_establish_mapped_filter() -> None:
    observed = rc_filter_netlist()
    observed = observed.model_copy(update={"unconnected_nets": {"unconnected": ("C1.1",)}})
    (entry,) = scan_rc_filter_map(rc_filter_map(), observed, "a" * 64).entries
    assert entry.status == "INCOMPLETE"
    assert entry.pin_nets["C1.1"] == ()


def test_open_capacitor_is_not_a_connected_parallel_branch() -> None:
    observed = rc_filter_netlist(fault="extra-parallel-capacitor")
    observed = observed.model_copy(update={"unconnected_nets": {"unconnected": ("C2.1",)}})
    (entry,) = scan_rc_filter_map(rc_filter_map(), observed, "a" * 64).entries
    assert entry.status == "COMPLETE"
    assert entry.unlisted_parallel_components == ()
