"""Reviewed resistor tolerance expands power-good electrical bounds."""

from fractions import Fraction

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.power_sequence_models import PowerSequenceMap
from kicad_tooling.hwrepo.power_sequence_resistance import power_good_resistance_bounds
from kicad_tooling.hwrepo.power_sequence_voltage import power_sequence_voltage_issues
from tests.power_sequence_support import power_sequence_map

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]


def _data():
    data = power_sequence_map().model_dump()
    data["stages"][0]["power_good_pullup"] = {
        "reference": "R1",
        "footprint": "Synthetic:R0603",
        "supply_net": "VIO",
        "minimum_ohms": 10000,
        "maximum_ohms": 10000,
        "basis": "Synthetic pull-up",
        "supply_voltage": {
            "minimum_v": 3,
            "maximum_v": 3.3,
            "maximum_drop_v": 0,
            "source": "Synthetic supply",
            "conditions": "Static",
        },
        "high_leakage": {"maximum_sink_ua": 30, "source": "Synthetic load", "conditions": "High"},
        "sink_limits": {
            "low_minimum_v": 0,
            "low_maximum_v": 0.4,
            "sink_capacity_ma": 0.33,
            "source": "Synthetic sink",
            "conditions": "Low",
        },
    }
    data["dependencies"][0].update(
        receiver_voltage={
            "high_required_v": 2.69,
            "absolute_maximum_v": 3.3,
            "source": "Synthetic receiver",
            "conditions": "Enabled",
        },
        receiver_low_limits={
            "absolute_minimum_v": 0,
            "low_maximum_v": 0.4,
            "source": "Synthetic receiver",
            "conditions": "Enabled",
        },
        rise_time={
            "maximum_capacitance_pf": 100,
            "initial_minimum_v": 0,
            "maximum_rise_us": 6,
            "source": "Synthetic load",
            "conditions": "RC",
        },
    )
    return data


@pytest.mark.design_lint_rule(rule_id="power.mapped_sequence_dependency_mismatch")
@pytest.mark.parametrize("tolerance", (0, 10))
def test_tolerance_changes_high_sink_and_rise_bounds(tolerance):
    data = _data()
    data["stages"][0]["power_good_pullup"]["tolerance_percent"] = tolerance
    sequence = PowerSequenceMap.model_validate(data)
    low, high = power_good_resistance_bounds(sequence.stages[0].power_good_pullup)
    assert (low, high) == (Fraction(10000 - 100 * tolerance), Fraction(10000 + 100 * tolerance))
    issues = power_sequence_voltage_issues(sequence).get("rail-b", ())
    assert any("minimum static input high" in issue for issue in issues) == bool(tolerance)
    assert any("sink capacity" in issue for issue in issues) == bool(tolerance)
    assert any("finite RC rise" in issue for issue in issues) == bool(tolerance)


@pytest.mark.parametrize("tolerance", (-1, 100, float("inf")))
def test_invalid_tolerance_rejected(tolerance):
    data = _data()
    data["stages"][0]["power_good_pullup"]["tolerance_percent"] = tolerance
    with pytest.raises(ValidationError):
        PowerSequenceMap.model_validate(data)
