"""Derating temperature must cover the selected reviewed thermal node."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.component_power_ratings import component_power_rating_checks
from tests.test_component_power_derating import curve
from tests.test_component_power_ratings import netlist, requirement
from tests.test_component_thermal_budget import thermal_spec

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def linked_spec(temperature, reference):
    spec = thermal_spec(100)
    entry = spec.requirements[0].model_dump()
    entry["power_derating"] = (
        curve(temperature).model_copy(update={"thermal_reference": reference}).model_dump()
    )
    return type(spec).model_validate({**spec.model_dump(), "requirements": (entry,)})


@pytest.mark.parametrize(
    ("temperature", "reference", "expected"),
    [
        (50, "ambient", "PASS"),
        (49, "ambient", "FAIL"),
        (60, "component", "PASS"),
        (59.99, "component", "FAIL"),
    ],
)
def test_linked_temperature_boundaries(temperature, reference, expected):
    checks = component_power_rating_checks(linked_spec(temperature, reference), netlist())
    assert (
        next(c for c in checks if c.id.endswith("/derating-thermal-reference")).status == expected
    )


def test_link_requires_budget_and_matching_native_identity():
    spec = linked_spec(60, "component")
    checks = component_power_rating_checks(spec, netlist(fault="wrong-part-id"))
    assert (
        next(c for c in checks if c.id.endswith("/derating-thermal-reference")).status
        == "NOT_APPLICABLE"
    )
    entry = spec.requirements[0].model_dump()
    entry["thermal_budget"] = None
    with pytest.raises(ValidationError, match="requires a steady-state thermal budget"):
        type(spec.requirements[0]).model_validate(entry)
    assert requirement().requirements[0].power_derating is None
