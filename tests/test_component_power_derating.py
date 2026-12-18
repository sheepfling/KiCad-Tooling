"""Reviewed derating curves bound component dissipation at temperature."""

from fractions import Fraction

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.component_power_derating import derated_power_at_temperature
from kicad_tooling.hwrepo.component_power_derating_models import ComponentPowerDerating
from kicad_tooling.hwrepo.component_power_ratings import component_power_rating_checks
from tests.test_component_power_ratings import netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def curve(temperature: float) -> ComponentPowerDerating:
    return ComponentPowerDerating.model_validate(
        {
            "maximum_operating_temperature_c": temperature,
            "temperature_basis": "Synthetic ambient at mounted resistor",
            "curve_basis": "Synthetic datasheet envelope",
            "points": (
                {"temperature_c": 25, "allowable_power_w": 0.25},
                {"temperature_c": 75, "allowable_power_w": 0.125},
                {"temperature_c": 125, "allowable_power_w": 0},
            ),
        }
    )


@pytest.mark.parametrize(
    "temperature,expected",
    ((25, Fraction(1, 4)), (50, Fraction(3, 16)), (125, Fraction(0)), (126, None)),
)
def test_interpolation_and_scope(temperature: float, expected: Fraction | None) -> None:
    assert derated_power_at_temperature(curve(temperature)) == expected


@pytest.mark.parametrize(
    "temperature,status", ((50, "PASS"), (75, "PASS"), (100, "FAIL"), (126, "NOT_APPLICABLE"))
)
def test_power_comparison(temperature: float, status: str) -> None:
    spec = requirement()
    entry = spec.requirements[0].model_dump()
    entry["power_derating"] = curve(temperature).model_dump()
    spec = type(spec).model_validate({**spec.model_dump(), "requirements": (entry,)})
    checks = component_power_rating_checks(spec, netlist())
    assert next(c for c in checks if c.id.endswith("/derating-power")).status == status
    bad = component_power_rating_checks(spec, netlist(fault="wrong-part-id"))
    assert next(c for c in bad if c.id.endswith("/derating-scope")).status == "NOT_APPLICABLE"


def test_curve_rejects_reversed_or_increasing_points() -> None:
    base = curve(50).model_dump()
    points = base["points"]
    for invalid in (tuple(reversed(points)), (points[0], points[0]), (points[-1], points[0])):
        with pytest.raises(ValidationError):
            ComponentPowerDerating.model_validate({**base, "points": invalid})
