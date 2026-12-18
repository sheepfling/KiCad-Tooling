"""Released and asserted injection can overlap during a falling transition."""

import pytest

from kicad_tooling.hwrepo.power_sequence_models import PowerSequenceMap
from kicad_tooling.hwrepo.power_sequence_voltage import power_sequence_voltage_issues
from tests.test_power_sequence_fall import _fall_data

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]


@pytest.mark.design_lint_rule(rule_id="power.mapped_sequence_dependency_mismatch")
@pytest.mark.parametrize(("injection_ua", "fails"), ((0, False), (100, True)))
def test_fall_includes_released_and_transition_injection(injection_ua, fails):
    data = _fall_data()
    del data["dependencies"][0]["receiver_voltage"]
    data["dependencies"][0]["fall_time"]["maximum_fall_us"] = 0.016
    data["dependencies"][0]["fall_time"]["maximum_source_ua"] = 100
    data["stages"][0]["power_good_pullup"]["high_source_load"] = {
        "maximum_source_ua": injection_ua,
        "source": "Synthetic released injection",
        "conditions": "Released",
    }
    issues = power_sequence_voltage_issues(PowerSequenceMap.model_validate(data))
    assert bool(issues) == fails
    if fails:
        assert "modeled fall" in issues["rail-b"][0]
