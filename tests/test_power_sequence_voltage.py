"""Reviewed static power-good high-state voltage bounds."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.power_sequence_models import PowerSequenceMap
from kicad_tooling.hwrepo.power_sequences import power_sequence_mismatches
from tests.power_sequence_support import (
    RULE_ID,
    lint_report,
    power_sequence_map,
    power_sequence_netlist,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]


def _data():
    data = power_sequence_map().model_dump()
    data["stages"][0]["power_good_pullup"] = {
        "reference": "R1",
        "footprint": "Synthetic:R0603",
        "supply_net": "VIO",
        "minimum_ohms": 4700,
        "maximum_ohms": 10000,
        "basis": "Synthetic PG requirement",
        "supply_voltage": {
            "minimum_v": 3.0,
            "maximum_v": 3.3,
            "maximum_drop_v": 0.1,
            "source": "Synthetic supply table",
            "conditions": "Reviewed static load",
        },
    }
    data["dependencies"][0]["receiver_voltage"] = {
        "high_required_v": 2.9,
        "absolute_maximum_v": 3.3,
        "source": "Synthetic enable table",
        "conditions": "Reviewed operating mode",
    }
    return data


@pytest.mark.parametrize(
    ("high", "absolute", "fails"), ((2.9, 3.3, False), (3.0, 3.3, True), (2.9, 3.2, True))
)
def test_static_high_bounds(high, absolute, fails):
    from kicad_tooling.hwrepo.power_sequence_voltage import power_sequence_voltage_issues

    data = _data()
    data["dependencies"][0]["receiver_voltage"].update(
        high_required_v=high, absolute_maximum_v=absolute
    )
    sequence = PowerSequenceMap.model_validate(data)
    issues = power_sequence_voltage_issues(sequence)
    assert bool(issues) == fails
    if fails:
        assert "rail-b" in issues
        assert "Synthetic supply table" in issues["rail-b"][0]
        assert "Synthetic enable table" in issues["rail-b"][0]


@pytest.mark.parametrize(
    "fault", ("missing-supply", "missing-pullup", "reversed", "negative-drop", "nonfinite")
)
def test_invalid_voltage_contract(fault):
    data = _data()
    pullup = data["stages"][0]["power_good_pullup"]
    if fault == "missing-supply":
        pullup.pop("supply_voltage")
    elif fault == "missing-pullup":
        data["stages"][0].pop("power_good_pullup")
    elif fault == "reversed":
        pullup["supply_voltage"]["minimum_v"] = 4
    elif fault == "negative-drop":
        pullup["supply_voltage"]["maximum_drop_v"] = -1
    else:
        pullup["supply_voltage"]["maximum_v"] = float("inf")
    with pytest.raises(ValidationError):
        PowerSequenceMap.model_validate(data)


def test_voltage_fault_is_reported_with_topology_fault():
    data = _data()
    data["dependencies"][0]["receiver_voltage"]["high_required_v"] = 3.0
    sequence = PowerSequenceMap.model_validate(data)
    observed = power_sequence_netlist()
    mismatches = power_sequence_mismatches(sequence, observed)
    assert {item.stage_id for item in mismatches} == {"rail-a", "rail-b"}
    findings = [
        item for item in lint_report(observed, sequence).findings if item.rule_id == RULE_ID
    ]
    assert len(findings) == 2
