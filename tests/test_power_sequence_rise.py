"""Synthetic controls for bounded power-good rise-time calculations."""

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
        "minimum_ohms": 4700,
        "maximum_ohms": 10000,
        "basis": "Synthetic pull-up",
        "supply_voltage": {
            "minimum_v": 3,
            "maximum_v": 3.3,
            "maximum_drop_v": 0,
            "source": "Synthetic supply",
            "conditions": "Static",
        },
    }
    data["dependencies"][0]["receiver_voltage"] = {
        "high_required_v": 2.7,
        "absolute_maximum_v": 3.3,
        "source": "Synthetic receiver",
        "conditions": "Enabled",
    }
    data["dependencies"][0]["rise_time"] = {
        "maximum_capacitance_pf": 100,
        "initial_minimum_v": 0,
        "maximum_rise_us": 3,
        "source": "Synthetic load estimate",
        "conditions": "Lumped RC",
    }
    return data


@pytest.mark.parametrize(("limit", "fails"), ((3, False), (2.31, False), (2.3, True), (1, True)))
def test_rise_time_bound(limit, fails):
    data = _data()
    data["dependencies"][0]["rise_time"]["maximum_rise_us"] = limit
    issues = power_sequence_voltage_issues(PowerSequenceMap.model_validate(data))
    assert bool(issues) == fails
    if fails:
        assert "modeled rise" in issues["rail-b"][0]


def test_unreachable_high_is_not_a_finite_rise():
    data = _data()
    data["dependencies"][0]["receiver_voltage"]["high_required_v"] = 3
    issues = power_sequence_voltage_issues(PowerSequenceMap.model_validate(data))
    assert any("finite RC rise" in issue for issue in issues["rail-b"])


def test_rise_requires_high_threshold_and_initial_below_threshold():
    data = _data()
    del data["dependencies"][0]["receiver_voltage"]
    with pytest.raises(ValidationError, match="Rise-time check requires"):
        PowerSequenceMap.model_validate(data)
    data = _data()
    data["dependencies"][0]["rise_time"]["initial_minimum_v"] = 2.7
    with pytest.raises(ValidationError, match="initial voltage"):
        PowerSequenceMap.model_validate(data)


def test_decimal_supply_drop_at_threshold_is_unreachable():
    data = _data()
    data["stages"][0]["power_good_pullup"]["supply_voltage"].update(
        minimum_v=3.3, maximum_v=3.3, maximum_drop_v=0.3
    )
    data["dependencies"][0]["receiver_voltage"].update(high_required_v=3.0, absolute_maximum_v=3.3)
    issues = power_sequence_voltage_issues(PowerSequenceMap.model_validate(data))
    assert any("finite RC rise" in issue for issue in issues["rail-b"])


def test_extreme_rc_product_reports_failure_without_overflow():
    data = _data()
    data["stages"][0]["power_good_pullup"]["maximum_ohms"] = 1e308
    data["dependencies"][0]["rise_time"]["maximum_capacitance_pf"] = 1e308
    issues = power_sequence_voltage_issues(PowerSequenceMap.model_validate(data))
    assert any("modeled rise" in issue and "exceeds" in issue for issue in issues["rail-b"])
