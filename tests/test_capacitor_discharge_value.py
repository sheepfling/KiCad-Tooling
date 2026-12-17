"""Validate the mapped discharge resistor's native nominal value."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_capacitor_discharge_path import discharge_path_netlist, discharge_resistor
from tests.test_capacitor_discharge_time import discharge_envelope
from tests.test_component_voltage_ratings import requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def bounded_resistor():
    return discharge_resistor().model_copy(
        update={
            "minimum_nominal_ohm": 900,
            "maximum_nominal_ohm": 1100,
            "value_basis": "Synthetic approved nominal range",
        }
    )


def value_checks(value):
    spec = requirement()
    envelope = discharge_envelope().model_copy(update={"resistor": bounded_resistor()})
    entry = spec.requirements[0].model_copy(update={"discharge_time": envelope})
    observed = discharge_path_netlist()
    part = observed.components["R1"].model_copy(update={"value": value})
    observed = observed.model_copy(update={"components": {**observed.components, "R1": part}})
    return component_voltage_rating_checks(
        spec.model_copy(update={"requirements": (entry,)}), observed
    )


@pytest.mark.parametrize(
    ("value", "status"),
    (
        ("900", "PASS"),
        ("1k", "PASS"),
        ("1.1k", "PASS"),
        ("2k", "FAIL"),
        ("unknown", "FAIL"),
    ),
)
def test_nominal_value_bounds(value, status):
    checks = value_checks(value)
    assert next(c for c in checks if c.id.endswith("/discharge-path")).status == status
    assert next(c for c in checks if c.id.endswith("/discharge-time")).status == (
        "PASS" if status == "PASS" else "NOT_APPLICABLE"
    )


def test_nominal_bounds_require_order_and_basis():
    resistor = bounded_resistor()
    for change in ({"value_basis": None}, {"minimum_nominal_ohm": 1200}):
        with pytest.raises(ValidationError):
            type(resistor).model_validate({**resistor.model_dump(), **change})
