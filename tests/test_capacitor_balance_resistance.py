"""Check balancing resistor nominal and tolerance evidence."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.capacitor_balance_resistance import balance_resistance_matches
from tests.test_capacitor_dc_balancing import balanced_stack

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def _resistor():
    spec, _ = balanced_stack()
    resistor = spec.series_sharing[0].dc_balancing[0]
    return type(resistor).model_validate(
        {
            **resistor.model_dump(),
            "minimum_ohms": 900,
            "maximum_ohms": 1100,
            "minimum_nominal_ohm": 900,
            "maximum_nominal_ohm": 1100,
            "nominal_basis": "Synthetic nominal range",
            "tolerance_fraction": 0.1,
            "tolerance_basis": "Synthetic tolerance",
        }
    )


@pytest.mark.parametrize(
    ("value", "expected"), [("1k", True), ("900", False), ("1100", False), ("unknown", False)]
)
def test_balance_native_resistance_must_fit_effective_bounds(value: str, expected: bool) -> None:
    assert balance_resistance_matches(_resistor(), value) is expected


def test_balance_tolerance_requires_nominal_scope_and_basis() -> None:
    resistor = _resistor()
    for update in (
        {"nominal_basis": None},
        {"tolerance_basis": None},
        {"minimum_nominal_ohm": 1200},
    ):
        with pytest.raises(ValidationError):
            type(resistor).model_validate({**resistor.model_dump(), **update})


def test_balance_tolerance_requires_a_feasible_nominal_value() -> None:
    resistor = _resistor()
    with pytest.raises(ValidationError, match="tolerance cannot fit"):
        type(resistor).model_validate({**resistor.model_dump(), "tolerance_fraction": 0.2})
