"""Persistent injection changes the attainable discharge voltage and time."""

from math import log

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.capacitor_discharge_time_models import CapacitorDischargeTime
from tests.test_capacitor_discharge_path import discharge_resistor
from tests.test_capacitor_discharge_stress import discharge_stress
from tests.test_capacitor_discharge_time import discharge_check, discharge_envelope

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(
    ("current", "duration", "expected"),
    ((0, 3, "PASS"), (0.0005, 3, "PASS"), (0.0005, 2.9, "FAIL"), (0.001, 100, "FAIL")),
)
def test_discharge_with_persistent_injection(current, duration, expected):
    envelope = CapacitorDischargeTime.model_validate(
        {
            **discharge_envelope(duration).model_dump(),
            "injection": {"maximum_current_a": current, "basis": "Synthetic backfeed"},
        }
    )
    check = discharge_check(envelope)
    assert check.status == expected
    if current < 0.001:
        assert check.observed == pytest.approx(log((10 - current * 1000) / (1 - current * 1000)))
    else:
        assert "prevents reaching" in check.detail
        assert check.observed is None
    assert discharge_check(envelope, fault="wrong-part-id").status == "NOT_APPLICABLE"


def test_discharge_injection_requires_nonnegative_sourced_bound():
    with pytest.raises(ValidationError):
        CapacitorDischargeTime.model_validate(
            {
                **discharge_envelope().model_dump(),
                "injection": {"maximum_current_a": -1, "basis": "Synthetic"},
            }
        )


def test_persistent_injection_requires_separate_stress_model():
    data = {
        **discharge_envelope().model_dump(),
        "resistor": discharge_resistor(),
        "stress": discharge_stress(),
        "injection": {"maximum_current_a": 0.0005, "basis": "Synthetic"},
    }
    with pytest.raises(ValidationError, match="separate stress model"):
        CapacitorDischargeTime.model_validate(data)
    data["injection"]["maximum_current_a"] = 0
    assert CapacitorDischargeTime.model_validate(data)
