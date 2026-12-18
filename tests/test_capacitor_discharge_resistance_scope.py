"""Discharge contracts must admit a toleranced resistor value."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.capacitor_discharge_time_models import CapacitorDischargeTime
from tests.test_capacitor_discharge_path import discharge_resistor
from tests.test_capacitor_discharge_stress import discharge_stress
from tests.test_capacitor_discharge_time import discharge_envelope

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(("tolerance", "valid"), [(0, True), (0.2, True), (0.4, False)])
def test_discharge_tolerance_feasibility(tolerance: float, valid: bool) -> None:
    resistor = discharge_resistor().model_copy(
        update={
            "tolerance_fraction": tolerance,
            "tolerance_basis": "Synthetic tolerance",
            "minimum_nominal_ohm": 500,
            "maximum_nominal_ohm": 1000,
            "value_basis": "Synthetic nominal range",
        }
    )
    payload = {
        **discharge_envelope().model_dump(),
        "resistor": resistor,
        "stress": discharge_stress(),
    }
    if valid:
        assert CapacitorDischargeTime.model_validate(payload)
    else:
        with pytest.raises(ValidationError, match="tolerance cannot fit"):
            CapacitorDischargeTime.model_validate(payload)


def test_discharge_nominal_scope_can_exclude_feasible_toleranced_value() -> None:
    resistor = discharge_resistor().model_copy(
        update={
            "tolerance_fraction": 0.2,
            "tolerance_basis": "Synthetic tolerance",
            "minimum_nominal_ohm": 500,
            "maximum_nominal_ohm": 600,
            "value_basis": "Synthetic nominal range",
        }
    )
    with pytest.raises(ValidationError, match="tolerance cannot fit"):
        CapacitorDischargeTime.model_validate(
            {
                **discharge_envelope().model_dump(),
                "resistor": resistor,
                "stress": discharge_stress(),
            }
        )
