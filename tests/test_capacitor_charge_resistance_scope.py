"""Check feasibility of charge resistor tolerance before native comparison."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.capacitor_rc_charge_models import CapacitorRcCharge
from tests.test_capacitor_rc_charge import charge_envelope
from tests.test_capacitor_rc_charge_path import charge_resistor

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(("tolerance", "valid"), [(0, True), (0.2, True), (0.4, False)])
def test_charge_tolerance_must_fit_series_bounds(tolerance: float, valid: bool) -> None:
    resistor = charge_resistor().model_copy(
        update={
            "tolerance_fraction": tolerance,
            "tolerance_basis": "Synthetic tolerance",
            "minimum_nominal_ohm": 100,
            "maximum_nominal_ohm": 200,
            "value_basis": "Synthetic nominal range",
        }
    )
    payload = {**charge_envelope().model_dump(), "resistor": resistor}
    if valid:
        assert CapacitorRcCharge.model_validate(payload)
    else:
        with pytest.raises(ValidationError, match="tolerance cannot fit"):
            CapacitorRcCharge.model_validate(payload)


def test_charge_nominal_range_must_intersect_tolerance_feasible_range() -> None:
    resistor = charge_resistor().model_copy(
        update={
            "tolerance_fraction": 0.2,
            "tolerance_basis": "Synthetic tolerance",
            "minimum_nominal_ohm": 100,
            "maximum_nominal_ohm": 110,
            "value_basis": "Synthetic nominal range",
        }
    )
    with pytest.raises(ValidationError, match="tolerance cannot fit"):
        CapacitorRcCharge.model_validate({**charge_envelope().model_dump(), "resistor": resistor})
