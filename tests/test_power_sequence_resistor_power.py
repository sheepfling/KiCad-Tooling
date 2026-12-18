"""Check continuous power limits for reviewed power-good pull-ups."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.power_sequence_models import PowerSequenceMap
from kicad_tooling.hwrepo.power_sequence_resistor_power import power_good_resistor_power_issues
from kicad_tooling.hwrepo.power_sequences import power_sequence_mismatches
from tests.power_sequence_support import (
    RULE_ID,
    lint_report,
    power_sequence_map,
    power_sequence_pullup_netlist,
)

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
        "supply_voltage": {
            "minimum_v": 3,
            "maximum_v": 3.3,
            "maximum_drop_v": 0,
            "source": "Synthetic supply",
            "conditions": "Static",
        },
        "sink_limits": {
            "low_minimum_v": 0,
            "low_maximum_v": 0.4,
            "sink_capacity_ma": 5,
            "source": "Synthetic sink",
            "conditions": "Asserted",
        },
        "resistor_power_limit": {
            "allowable_w": 0.023,
            "maximum_utilization_fraction": 0.5,
            "source": "Synthetic derating",
            "conditions": "Continuous",
        },
    }
    return data


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize(("tolerance", "fails"), ((0, False), (10, True)))
def test_asserted_power_uses_minimum_resistance(tolerance, fails):
    data = _data()
    data["stages"][0]["power_good_pullup"]["tolerance_percent"] = tolerance
    sequence = PowerSequenceMap.model_validate(data)
    issues = power_good_resistor_power_issues(sequence.stages[0].power_good_pullup)
    assert bool(issues) == fails
    if fails:
        assert "Synthetic derating" in issues[0]
    observed = power_sequence_pullup_netlist()
    observed = observed.model_copy(
        update={
            "components": {
                **observed.components,
                "R1": observed.components["R1"].model_copy(update={"value": "1k"}),
            }
        }
    )
    mismatches = power_sequence_mismatches(sequence, observed)
    assert bool(mismatches) == fails
    findings = [f for f in lint_report(observed, sequence).findings if f.rule_id == RULE_ID]
    assert bool(findings) == fails
    if fails:
        assert any("dissipation" in issue for issue in findings[0].evidence["issues"])


def test_power_limit_requires_sink_and_valid_utilization():
    data = _data()
    pullup = data["stages"][0]["power_good_pullup"]
    del pullup["sink_limits"]
    with pytest.raises(ValidationError, match="requires sink limits"):
        PowerSequenceMap.model_validate(data)
    data = _data()
    data["stages"][0]["power_good_pullup"]["resistor_power_limit"][
        "maximum_utilization_fraction"
    ] = 1.1
    with pytest.raises(ValidationError):
        PowerSequenceMap.model_validate(data)
