"""Reviewed low output bounds can extend the released rise transition."""

import pytest

from kicad_tooling.hwrepo.power_sequence_models import PowerSequenceMap
from kicad_tooling.hwrepo.power_sequence_voltage import power_sequence_voltage_issues
from tests.test_power_sequence_rise import _data

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]


@pytest.mark.design_lint_rule(rule_id="power.mapped_sequence_dependency_mismatch")
@pytest.mark.parametrize(("low_minimum", "fails"), ((0, False), (-1, True)))
def test_rise_includes_reviewed_low_voltage(low_minimum, fails):
    data = _data()
    data["dependencies"][0]["rise_time"]["maximum_rise_us"] = 2.31
    data["stages"][0]["power_good_pullup"]["sink_limits"] = {
        "low_minimum_v": low_minimum,
        "low_maximum_v": 0.4,
        "sink_capacity_ma": 2,
        "source": "Synthetic sink",
        "conditions": "Asserted",
    }
    issues = power_sequence_voltage_issues(PowerSequenceMap.model_validate(data))
    assert bool(issues) == fails
    if fails:
        assert "modeled rise" in issues["rail-b"][0]
