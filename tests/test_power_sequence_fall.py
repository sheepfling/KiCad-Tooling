"""Reviewed power-good falling transitions with a resistive sink."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.power_sequence_models import PowerSequenceMap
from kicad_tooling.hwrepo.power_sequence_voltage import power_sequence_voltage_issues
from tests.power_sequence_support import RULE_ID
from tests.test_power_sequence_rise import _data

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]


def _fall_data():
    data = _data()
    del data["dependencies"][0]["rise_time"]
    data["dependencies"][0]["fall_time"] = {
        "maximum_capacitance_pf": 100,
        "maximum_sink_ohms": 100,
        "initial_maximum_v": 3.3,
        "low_required_v": 0.8,
        "maximum_source_ua": 0,
        "maximum_fall_us": 0.1,
        "source": "Synthetic output model",
        "conditions": "Asserted transition",
    }
    return data


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize(("limit", "fails"), ((0.1, False), (0.01, True)))
def test_fall_time_limit(limit, fails):
    data = _fall_data()
    data["dependencies"][0]["fall_time"]["maximum_fall_us"] = limit
    issues = power_sequence_voltage_issues(PowerSequenceMap.model_validate(data))
    assert bool(issues) == fails
    if fails:
        assert "modeled fall" in issues["rail-b"][0]


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_fall_cannot_reach_low_with_strong_pullup():
    data = _fall_data()
    data["stages"][0]["power_good_pullup"]["minimum_ohms"] = 100
    issues = power_sequence_voltage_issues(PowerSequenceMap.model_validate(data))
    assert any("cannot reach low threshold" in issue for issue in issues["rail-b"])


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_fall_includes_simultaneous_source_current():
    data = _fall_data()
    data["dependencies"][0]["fall_time"]["maximum_source_ua"] = 10000
    issues = power_sequence_voltage_issues(PowerSequenceMap.model_validate(data))
    assert any("cannot reach low threshold" in issue for issue in issues["rail-b"])


def test_fall_requires_supply_and_valid_threshold():
    data = _fall_data()
    data["dependencies"][0]["fall_time"]["low_required_v"] = 0
    with pytest.raises(ValidationError):
        PowerSequenceMap.model_validate(data)
    data = _fall_data()
    del data["stages"][0]["power_good_pullup"]["supply_voltage"]
    with pytest.raises(ValidationError, match="Fall-time check requires"):
        PowerSequenceMap.model_validate(data)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_fall_threshold_must_reach_receiver_low():
    data = _fall_data()
    data["stages"][0]["power_good_pullup"]["sink_limits"] = {
        "low_minimum_v": 0,
        "low_maximum_v": 0.4,
        "sink_capacity_ma": 1,
        "source": "Synthetic sink",
        "conditions": "Enabled",
    }
    data["dependencies"][0]["receiver_low_limits"] = {
        "absolute_minimum_v": -0.3,
        "low_maximum_v": 0.7,
        "source": "Synthetic receiver",
        "conditions": "Enabled",
    }
    with pytest.raises(ValidationError, match="receiver low threshold"):
        PowerSequenceMap.model_validate(data)
    data["dependencies"][0]["fall_time"]["low_required_v"] = 0.7
    assert PowerSequenceMap.model_validate(data)
