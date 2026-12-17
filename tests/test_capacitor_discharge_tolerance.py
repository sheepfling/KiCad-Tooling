"""Check discharge bounds against mapped nominal resistance and tolerance."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_capacitor_discharge_path import discharge_path_netlist
from tests.test_capacitor_discharge_stress import discharge_stress
from tests.test_capacitor_discharge_time import discharge_envelope
from tests.test_capacitor_discharge_value import bounded_resistor
from tests.test_component_voltage_ratings import requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def tolerance_resistor(fraction):
    return bounded_resistor().model_copy(
        update={
            "tolerance_fraction": fraction,
            "tolerance_basis": "Synthetic tolerance",
        }
    )


def tolerance_checks(fraction):
    spec = requirement()
    envelope = discharge_envelope().model_copy(
        update={
            "resistor": tolerance_resistor(fraction),
            "stress": discharge_stress(),
        }
    )
    entry = spec.requirements[0].model_copy(update={"discharge_time": envelope})
    return component_voltage_rating_checks(
        spec.model_copy(update={"requirements": (entry,)}), discharge_path_netlist()
    )


@pytest.mark.parametrize(("fraction", "expected"), ((0, "PASS"), (0.5, "FAIL"), (0.51, "FAIL")))
def test_tolerance_bounds(fraction, expected):
    checks = tolerance_checks(fraction)
    assert next(c for c in checks if c.id.endswith("/discharge-path")).status == expected
    assert next(c for c in checks if c.id.endswith("/discharge-time")).status == (
        "PASS" if expected == "PASS" else "NOT_APPLICABLE"
    )


def test_tolerance_requires_nominal_bounds_and_basis():
    resistor = bounded_resistor()
    for update in (
        {"tolerance_fraction": 0.1},
        {"tolerance_fraction": 1, "tolerance_basis": "Synthetic"},
        {
            "minimum_nominal_ohm": None,
            "maximum_nominal_ohm": None,
            "value_basis": None,
            "tolerance_fraction": 0.1,
            "tolerance_basis": "Synthetic",
        },
    ):
        with pytest.raises(ValidationError):
            type(resistor).model_validate({**resistor.model_dump(), **update})
