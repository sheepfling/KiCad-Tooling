"""Reviewed power-good leakage bounds affect DC and rise-time checks."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.power_sequence_models import PowerSequenceMap
from kicad_tooling.hwrepo.power_sequence_voltage import power_sequence_voltage_issues
from tests.power_sequence_support import power_sequence_map

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]


def _data():
    data = power_sequence_map().model_dump()
    data["stages"][0]["power_good_pullup"] = {
        "reference": "R1",
        "footprint": "Synthetic:R0603",
        "supply_net": "VIO",
        "minimum_ohms": 4700,
        "maximum_ohms": 10000,
        "basis": "Synthetic pull-up",
        "supply_voltage": {
            "minimum_v": 3,
            "maximum_v": 3.3,
            "maximum_drop_v": 0,
            "source": "Synthetic supply",
            "conditions": "Static",
        },
    }
    data["dependencies"][0]["receiver_voltage"] = {
        "high_required_v": 2.7,
        "absolute_maximum_v": 3.3,
        "source": "Synthetic receiver",
        "conditions": "Enabled",
    }
    data["dependencies"][0]["rise_time"] = {
        "maximum_capacitance_pf": 100,
        "initial_minimum_v": 0,
        "maximum_rise_us": 2.5,
        "source": "Synthetic load",
        "conditions": "Lumped RC",
    }
    return data


@pytest.mark.design_lint_rule(rule_id="power.mapped_sequence_dependency_mismatch")
@pytest.mark.parametrize(
    ("leakage", "dc_fault", "rise_fault"), ((0, False, False), (20, False, True), (50, True, True))
)
def test_high_leakage_changes_static_and_dynamic_bounds(leakage, dc_fault, rise_fault):
    data = _data()
    data["stages"][0]["power_good_pullup"]["high_leakage"] = {
        "maximum_sink_ua": leakage,
        "source": "Synthetic total leakage",
        "conditions": "Released output",
    }
    issues = power_sequence_voltage_issues(PowerSequenceMap.model_validate(data)).get("rail-b", ())
    assert any("minimum static input high" in issue for issue in issues) == dc_fault
    assert (
        any("modeled rise" in issue or "finite RC rise" in issue for issue in issues) == rise_fault
    )
    if issues:
        assert any("Synthetic total leakage" in issue for issue in issues)


def test_leakage_requires_supply_and_nonnegative_bound():
    data = _data()
    pullup = data["stages"][0]["power_good_pullup"]
    pullup["high_leakage"] = {"maximum_sink_ua": -1, "source": "Synthetic", "conditions": "Static"}
    with pytest.raises(ValidationError):
        PowerSequenceMap.model_validate(data)
    pullup["high_leakage"]["maximum_sink_ua"] = 1
    del pullup["supply_voltage"]
    with pytest.raises(ValidationError, match="leakage requires supply"):
        PowerSequenceMap.model_validate(data)
