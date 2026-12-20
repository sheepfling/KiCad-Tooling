"""Replay retained crystal load calculations without losing decimal precision."""

import pytest
from pydantic import ValidationError

from tests.test_crystal_networks import crystal_map, crystal_netlist, report

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.evidence_lint,
    pytest.mark.design_lint_rule(rule_id="oscillator.crystal_load_network_mismatch"),
]


def test_retained_load_calculation_rejects_altered_bounds() -> None:
    entry = report(crystal_netlist(), crystal_map()).crystal_network_coverage.entries[0]
    assert entry.status == "COMPLETE"
    assert type(entry).model_validate_json(entry.model_dump_json()) == entry
    for change in (
        {"calculated_minimum_load_pf": 11},
        {"calculated_maximum_load_pf": 11},
        {"exact_capacitance_pf": {}},
        {"target_maximum_load_pf": 10},
        {"capacitor_tolerance_percent": {"C1": 5}},
    ):
        with pytest.raises(ValidationError, match="Crystal load|Complete crystal"):
            type(entry).model_validate({**entry.model_dump(), **change})


def test_decimal_capacitors_replay_exactly() -> None:
    entry = report(
        crystal_netlist(c1_value="22.1234567890123456789pF"), crystal_map()
    ).crystal_network_coverage.entries[0]
    assert entry.exact_capacitance_pf["C1"] == "22.1234567890123456789"
    assert type(entry).model_validate_json(entry.model_dump_json()) == entry


def test_missing_capacitor_keeps_partial_evidence() -> None:
    entry = report(
        crystal_netlist(c1_value="unknown"), crystal_map()
    ).crystal_network_coverage.entries[0]
    assert entry.status == "INCOMPLETE"
    assert set(entry.exact_capacitance_pf) == {"C2"}
    assert type(entry).model_validate_json(entry.model_dump_json()) == entry
