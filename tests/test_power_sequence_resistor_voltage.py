"""Reviewed continuous working-voltage limits for power-good pull-ups."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.power_sequence_models import PowerSequenceMap
from kicad_tooling.hwrepo.power_sequence_resistor_power import power_good_resistor_power_issues
from kicad_tooling.hwrepo.power_sequence_resistor_stress import power_good_asserted_voltage_v
from kicad_tooling.hwrepo.power_sequence_resistor_voltage import (
    power_good_resistor_voltage_issues,
)
from kicad_tooling.hwrepo.power_sequences import power_sequence_mismatches
from tests.power_sequence_support import (
    RULE_ID,
    lint_report,
    power_sequence_pullup_netlist,
)
from tests.test_power_sequence_resistor_power import _data

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]


def _voltage_data():
    data = _data()
    pullup = data["stages"][0]["power_good_pullup"]
    del pullup["resistor_power_limit"]
    pullup["resistor_voltage_limit"] = {
        "allowable_v": 6.6,
        "maximum_utilization_fraction": 0.5,
        "source": "Synthetic working voltage",
        "conditions": "Continuous",
    }
    return data


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize(("allowable", "fails"), ((6.6, False), (6.59, True)))
def test_working_voltage_inclusive_boundary(allowable, fails):
    data = _voltage_data()
    data["stages"][0]["power_good_pullup"]["resistor_voltage_limit"]["allowable_v"] = allowable
    sequence = PowerSequenceMap.model_validate(data)
    issues = power_good_resistor_voltage_issues(sequence.stages[0].power_good_pullup)
    assert bool(issues) == fails
    if fails:
        assert "Synthetic working voltage" in issues[0]
    observed = power_sequence_pullup_netlist()
    observed = observed.model_copy(
        update={
            "components": {
                **observed.components,
                "R1": observed.components["R1"].model_copy(update={"value": "1k"}),
            }
        }
    )
    assert bool(power_sequence_mismatches(sequence, observed)) == fails
    findings = [f for f in lint_report(observed, sequence).findings if f.rule_id == RULE_ID]
    assert bool(findings) == fails


def test_working_voltage_requires_sink_and_valid_derating():
    data = _voltage_data()
    del data["stages"][0]["power_good_pullup"]["sink_limits"]
    with pytest.raises(ValidationError, match="voltage requires sink limits"):
        PowerSequenceMap.model_validate(data)
    data = _voltage_data()
    data["stages"][0]["power_good_pullup"]["resistor_voltage_limit"][
        "maximum_utilization_fraction"
    ] = 1.1
    with pytest.raises(ValidationError):
        PowerSequenceMap.model_validate(data)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize(("low_max", "expected"), ((0.4, 3.3), (7, 4)))
def test_resistor_stress_uses_both_voltage_endpoints(low_max, expected):
    data = _voltage_data()
    pullup = data["stages"][0]["power_good_pullup"]
    pullup["supply_voltage"]["minimum_v"] = 3
    pullup["sink_limits"]["low_maximum_v"] = low_max
    pullup["resistor_power_limit"] = {
        "allowable_w": 0.012,
        "maximum_utilization_fraction": 1,
        "source": "Synthetic power rating",
        "conditions": "Continuous",
    }
    requirement = PowerSequenceMap.model_validate(data).stages[0].power_good_pullup
    assert float(power_good_asserted_voltage_v(requirement)) == expected
    assert bool(power_good_resistor_power_issues(requirement)) == (expected == 4)
