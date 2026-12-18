"""Simultaneous sources into a reviewed power-off clamp."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.power_sequence_models import PowerSequenceMap
from kicad_tooling.hwrepo.power_sequence_voltage import power_sequence_voltage_issues
from tests.test_power_sequence_clamp import _data

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]


@pytest.mark.design_lint_rule(rule_id="power.mapped_sequence_dependency_mismatch")
@pytest.mark.parametrize(("additional_ma", "fails"), ((0, False), (0.1, True)))
def test_power_off_clamp_includes_simultaneous_source(additional_ma, fails):
    data = _data()
    off = data["dependencies"][0]["power_off_limits"]
    off["clamp_current"]["allowable_injection_ma"] = 3
    off["additional_source_load"] = {
        "maximum_source_ma": additional_ma,
        "source": "Synthetic auxiliary driver",
        "conditions": "Driver active while receiver is off",
    }
    issues = power_sequence_voltage_issues(PowerSequenceMap.model_validate(data))
    assert bool(issues) == fails
    if fails:
        assert "Synthetic auxiliary driver" in issues["rail-b"][0]


def test_additional_source_requires_clamp_limit():
    data = _data()
    off = data["dependencies"][0]["power_off_limits"]
    del off["clamp_current"]
    off["additional_source_load"] = {
        "maximum_source_ma": 0.1,
        "source": "Synthetic auxiliary driver",
        "conditions": "Receiver off",
    }
    with pytest.raises(ValidationError, match="requires a clamp current limit"):
        PowerSequenceMap.model_validate(data)
