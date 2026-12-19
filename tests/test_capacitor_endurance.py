"""Reviewed capacitor endurance applies only within temperature scope."""

import pytest

from kicad_tooling.hwrepo.capacitor_endurance_models import CapacitorEnduranceScope
from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_capacitor_ripple_thermal import thermal_spec
from tests.test_component_voltage_ratings import netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def endurance_spec(*, hours: float = 1000, maximum: float = 80):
    spec = thermal_spec(75)
    entry = spec.requirements[0].model_dump()
    entry["ripple_spectrum"]["endurance"] = CapacitorEnduranceScope(
        minimum_component_c=50,
        minimum_rated_c=40,
        maximum_rated_c=maximum,
        required_service_h=hours,
        minimum_rated_endurance_h=1000,
        service_basis="Synthetic mission",
        rating_basis="Synthetic endurance",
        conditions_basis="Synthetic matched voltage and temperature",
    ).model_dump()
    return type(spec).model_validate({**spec.model_dump(), "requirements": (entry,)})


@pytest.mark.parametrize(
    ("hours", "maximum", "scope", "service"),
    [
        (1000, 71.25, "PASS", "PASS"),
        (1001, 80, "PASS", "FAIL"),
        (1000, 71.24, "FAIL", "NOT_APPLICABLE"),
    ],
)
def test_endurance_scope(hours: float, maximum: float, scope: str, service: str) -> None:
    spec = endurance_spec(hours=hours, maximum=maximum)
    checks = component_voltage_rating_checks(spec, netlist())
    assert next(c for c in checks if c.id.endswith("/endurance-temperature-scope")).status == scope
    assert next(c for c in checks if c.id.endswith("/endurance-service-hours")).status == service
    missing = component_voltage_rating_checks(spec, netlist(fault="wrong-part-id"))
    assert (
        next(c for c in missing if c.id.endswith("/endurance-service-hours")).status
        == "NOT_APPLICABLE"
    )
