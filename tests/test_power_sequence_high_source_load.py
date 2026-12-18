"""Released-state injected current can exceed the receiver absolute limit."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.power_sequence_high_voltage import power_good_maximum_high_v
from kicad_tooling.hwrepo.power_sequence_models import PowerSequenceMap
from kicad_tooling.hwrepo.power_sequence_voltage import power_sequence_voltage_issues
from tests.power_sequence_support import RULE_ID
from tests.test_power_sequence_high_leakage import _data

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize(("current", "fails"), ((0, False), (10, True)))
def test_high_source_load_includes_resistance_tolerance(current, fails):
    data = _data()
    del data["dependencies"][0]["rise_time"]
    pullup = data["stages"][0]["power_good_pullup"]
    pullup["tolerance_percent"] = 10
    pullup["high_source_load"] = {
        "maximum_source_ua": current,
        "source": "Synthetic external pull-up source",
        "conditions": "Released state",
    }
    sequence = PowerSequenceMap.model_validate(data)
    voltage = power_good_maximum_high_v(sequence.stages[0].power_good_pullup)
    assert str(voltage) == ("341/100" if fails else "33/10")
    issues = power_sequence_voltage_issues(sequence)
    assert bool(issues) == fails
    if fails:
        assert "absolute input maximum" in issues["rail-b"][0]
        assert "Synthetic external pull-up source" in issues["rail-b"][0]


def test_high_source_load_requires_supply_bounds():
    data = _data()
    pullup = data["stages"][0]["power_good_pullup"]
    pullup.pop("supply_voltage")
    pullup["high_source_load"] = {
        "maximum_source_ua": 1,
        "source": "Synthetic source",
        "conditions": "Released",
    }
    with pytest.raises(ValidationError, match="high source load requires supply"):
        PowerSequenceMap.model_validate(data)
