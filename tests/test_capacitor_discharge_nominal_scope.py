"""Reject discharge contracts with contradictory nominal and stress bounds."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.capacitor_discharge_time_models import CapacitorDischargeTime
from tests.test_capacitor_discharge_path import discharge_resistor
from tests.test_capacitor_discharge_time import discharge_envelope

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def test_nominal_discharge_range_must_fit_time_bound() -> None:
    resistor = discharge_resistor().model_copy(
        update={
            "minimum_nominal_ohm": 100,
            "maximum_nominal_ohm": 200,
            "value_basis": "Synthetic nominal range",
        }
    )
    envelope = discharge_envelope()
    payload = {**envelope.model_dump(), "resistor": resistor}
    assert CapacitorDischargeTime.model_validate(payload)
    with pytest.raises(ValidationError, match="exceeds the time bound"):
        CapacitorDischargeTime.model_validate({**payload, "maximum_discharge_resistance_ohm": 199})


def test_nominal_discharge_range_must_fit_stress_bound() -> None:
    from tests.test_capacitor_discharge_stress import discharge_stress

    resistor = discharge_resistor().model_copy(
        update={
            "minimum_nominal_ohm": 100,
            "maximum_nominal_ohm": 200,
            "value_basis": "Synthetic nominal range",
        }
    )
    stress = discharge_stress().model_copy(update={"minimum_resistance_ohm": 101})
    with pytest.raises(ValidationError, match="below the stress bound"):
        CapacitorDischargeTime.model_validate(
            {**discharge_envelope().model_dump(), "resistor": resistor, "stress": stress}
        )
