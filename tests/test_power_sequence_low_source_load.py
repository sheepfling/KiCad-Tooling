"""Reviewed external source current adds to power-good sink demand."""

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
        "minimum_ohms": 4000,
        "maximum_ohms": 10000,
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
            "sink_capacity_ma": 1,
            "source": "Synthetic sink",
            "conditions": "Asserted",
        },
    }
    return data


@pytest.mark.design_lint_rule(rule_id="power.mapped_sequence_dependency_mismatch")
@pytest.mark.parametrize(("load", "fails"), ((0, False), (0.175, False), (0.176, True)))
def test_additional_source_load_counts_toward_sink_capacity(load, fails):
    data = _data()
    data["stages"][0]["power_good_pullup"]["low_source_load"] = {
        "maximum_source_ma": load,
        "source": "Synthetic external source",
        "conditions": "Low",
    }
    issues = power_sequence_voltage_issues(PowerSequenceMap.model_validate(data))
    assert bool(issues) == fails
    if fails:
        assert "sink capacity" in issues["rail-b"][0]
        assert "Synthetic external source" in issues["rail-b"][0]


def test_source_load_requires_sink_limits():
    data = _data()
    pullup = data["stages"][0]["power_good_pullup"]
    pullup["low_source_load"] = {"maximum_source_ma": 1, "source": "Synthetic", "conditions": "Low"}
    del pullup["sink_limits"]
    with pytest.raises(ValidationError, match="source load requires sink limits"):
        PowerSequenceMap.model_validate(data)
    pullup["low_source_load"]["maximum_source_ma"] = -1
    with pytest.raises(ValidationError):
        PowerSequenceMap.model_validate(data)
