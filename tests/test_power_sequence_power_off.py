"""Power-off input limits for mapped power-good pull-ups."""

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
        "basis": "Synthetic PG pull-up",
    }
    data["dependencies"][0]["power_off_limits"] = {
        "pullup_maximum_v": 3.3,
        "receiver_absolute_maximum_v": 0.3,
        "source": "Synthetic unpowered input rating",
        "conditions": "Receiver supply off",
    }
    return data


@pytest.mark.parametrize(
    ("voltage", "fails"), ((0, False), (0.3, False), (0.31, True), (3.3, True))
)
def test_power_off_limit(voltage, fails):
    data = _data()
    data["dependencies"][0]["power_off_limits"]["pullup_maximum_v"] = voltage
    issues = power_sequence_voltage_issues(PowerSequenceMap.model_validate(data))
    assert bool(issues) == fails
    if fails:
        assert "unpowered input absolute maximum" in issues["rail-b"][0]
        assert "Synthetic unpowered input rating" in issues["rail-b"][0]


def test_power_off_check_requires_mapped_pullup():
    data = _data()
    del data["stages"][0]["power_good_pullup"]
    with pytest.raises(ValidationError, match="Power-off limits require"):
        PowerSequenceMap.model_validate(data)
