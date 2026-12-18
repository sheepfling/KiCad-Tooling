"""Reviewed power-good sink current and low-state limits."""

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
            "maximum_drop_v": 0.1,
            "source": "Synthetic supply",
            "conditions": "Static",
        },
        "sink_limits": {
            "low_minimum_v": 0,
            "low_maximum_v": 0.4,
            "sink_capacity_ma": 1,
            "source": "Synthetic PG sink guarantee",
            "conditions": "Specified load",
        },
    }
    data["dependencies"][0]["receiver_low_limits"] = {
        "absolute_minimum_v": 0,
        "low_maximum_v": 0.4,
        "source": "Synthetic enable limits",
        "conditions": "Enabled",
    }
    return data


@pytest.mark.parametrize(
    ("capacity", "low_max", "low_min", "expected"),
    (
        (1, 0.4, 0, None),
        (0.825, 0.4, 0, None),
        (0.8, 0.4, 0, "sink capacity"),
        (1, 0.5, 0, "low threshold"),
        (1, 0.4, -0.1, "absolute minimum"),
    ),
)
def test_sink_limits(capacity, low_max, low_min, expected):
    data = _data()
    data["stages"][0]["power_good_pullup"]["sink_limits"].update(
        sink_capacity_ma=capacity, low_maximum_v=low_max, low_minimum_v=low_min
    )
    issues = power_sequence_voltage_issues(PowerSequenceMap.model_validate(data))
    if expected is None:
        assert not issues
    else:
        assert expected in issues["rail-b"][0]


def test_sink_check_requires_reviewed_supply_and_sink():
    data = _data()
    del data["stages"][0]["power_good_pullup"]["sink_limits"]
    with pytest.raises(ValidationError, match="requires predecessor pull-up"):
        PowerSequenceMap.model_validate(data)
    data = _data()
    del data["stages"][0]["power_good_pullup"]["supply_voltage"]
    with pytest.raises(ValidationError):
        PowerSequenceMap.model_validate(data)


@pytest.mark.design_lint_rule(rule_id="power.mapped_sequence_dependency_mismatch")
@pytest.mark.parametrize(("capacity", "fails"), ((0.825, False), (0.8, True)))
def test_sink_capacity_is_checked_without_receiver_low_limits(capacity, fails):
    data = _data()
    del data["dependencies"][0]["receiver_low_limits"]
    data["stages"][0]["power_good_pullup"]["sink_limits"]["sink_capacity_ma"] = capacity
    issues = power_sequence_voltage_issues(PowerSequenceMap.model_validate(data)).get("rail-b", ())
    assert any("sink capacity" in issue for issue in issues) == fails
    if fails:
        assert "Synthetic PG sink guarantee" in issues[0]
