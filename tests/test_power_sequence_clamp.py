"""Reviewed power-off clamp current limits and resistance tolerance."""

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
        "minimum_ohms": 1000,
        "maximum_ohms": 1000,
        "basis": "Synthetic pull-up",
    }
    data["dependencies"][0]["power_off_limits"] = {
        "pullup_maximum_v": 3.3,
        "receiver_absolute_maximum_v": 3.3,
        "source": "Synthetic off state",
        "conditions": "Receiver off",
        "clamp_current": {
            "clamp_minimum_v": 0.3,
            "allowable_injection_ma": 3,
            "source": "Synthetic clamp",
            "conditions": "Receiver off",
        },
    }
    return data


@pytest.mark.design_lint_rule(rule_id="power.mapped_sequence_dependency_mismatch")
@pytest.mark.parametrize(("tolerance", "fails"), ((0, False), (10, True)))
def test_clamp_current_uses_minimum_resistance(tolerance, fails):
    data = _data()
    data["stages"][0]["power_good_pullup"]["tolerance_percent"] = tolerance
    issues = power_sequence_voltage_issues(PowerSequenceMap.model_validate(data))
    assert bool(issues) == fails
    if fails:
        assert "clamp injection" in issues["rail-b"][0]
        assert "Synthetic clamp" in issues["rail-b"][0]


def test_clamp_below_conduction_and_invalid_limit():
    data = _data()
    off = data["dependencies"][0]["power_off_limits"]
    off["pullup_maximum_v"] = 0.2
    assert not power_sequence_voltage_issues(PowerSequenceMap.model_validate(data))
    off["clamp_current"]["allowable_injection_ma"] = 0
    with pytest.raises(ValidationError):
        PowerSequenceMap.model_validate(data)
