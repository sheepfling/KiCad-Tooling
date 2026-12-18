"""Charge resistor tolerance requires an explicit nominal basis."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.capacitor_rc_charge_path_models import CapacitorChargeResistor
from tests.test_capacitor_rc_charge_path import charge_resistor

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(
    "update",
    [
        {"tolerance_fraction": 0.1},
        {"tolerance_basis": "Synthetic tolerance"},
        {"tolerance_fraction": 0.1, "tolerance_basis": "Synthetic tolerance"},
    ],
)
def test_incomplete_tolerance_metadata_is_rejected(update: dict[str, object]) -> None:
    with pytest.raises(ValidationError, match="tolerance requires"):
        CapacitorChargeResistor.model_validate({**charge_resistor().model_dump(), **update})


def test_complete_tolerance_metadata_is_accepted() -> None:
    assert CapacitorChargeResistor.model_validate(
        {
            **charge_resistor().model_dump(),
            "tolerance_fraction": 0.1,
            "tolerance_basis": "Synthetic tolerance",
            "minimum_nominal_ohm": 100,
            "maximum_nominal_ohm": 200,
            "value_basis": "Synthetic nominal range",
        }
    )
