"""A released power-good net can begin above the authored timing voltage."""

import pytest

from kicad_tooling.hwrepo.power_sequence_models import PowerSequenceMap
from kicad_tooling.hwrepo.power_sequence_voltage import power_sequence_voltage_issues
from tests.test_power_sequence_fall import _fall_data

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]


@pytest.mark.design_lint_rule(rule_id="power.mapped_sequence_dependency_mismatch")
@pytest.mark.parametrize(("injection_ua", "fails"), ((0, False), (100, True)))
def test_fall_includes_released_high_injection(injection_ua, fails):
    data = _fall_data()
    del data["dependencies"][0]["receiver_voltage"]
    data["dependencies"][0]["fall_time"]["maximum_fall_us"] = 0.016
    data["stages"][0]["power_good_pullup"]["high_source_load"] = {
        "maximum_source_ua": injection_ua,
        "source": "Synthetic injection",
        "conditions": "Released",
    }
    issues = power_sequence_voltage_issues(PowerSequenceMap.model_validate(data))
    assert bool(issues) == fails
    if fails:
        assert "modeled fall" in issues["rail-b"][0]


@pytest.mark.design_lint_rule(rule_id="power.mapped_sequence_dependency_mismatch")
@pytest.mark.parametrize(("load_ma", "fails"), ((0, False), (1, True)))
def test_fall_includes_reviewed_asserted_source_load(load_ma, fails):
    data = _fall_data()
    del data["dependencies"][0]["receiver_voltage"]
    data["dependencies"][0]["fall_time"]["maximum_fall_us"] = 0.0155
    pullup = data["stages"][0]["power_good_pullup"]
    pullup["sink_limits"] = {
        "low_minimum_v": 0,
        "low_maximum_v": 0.4,
        "sink_capacity_ma": 10,
        "source": "Synthetic sink",
        "conditions": "Asserted",
    }
    pullup["low_source_load"] = {
        "maximum_source_ma": load_ma,
        "source": "Synthetic source",
        "conditions": "Asserted",
    }
    issues = power_sequence_voltage_issues(PowerSequenceMap.model_validate(data))
    assert bool(issues) == fails
    if fails:
        assert "modeled fall" in issues["rail-b"][0]
