"""ESR temperature data must cover the reviewed thermal envelope."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.capacitor_ripple_thermal_models import CapacitorEsrTemperatureScope
from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_capacitor_ripple_thermal import thermal_spec
from tests.test_component_voltage_ratings import netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(
    ("low", "high", "scope", "thermal"),
    [
        (50, 71.25, "PASS", "PASS"),
        (51, 80, "FAIL", "NOT_APPLICABLE"),
        (40, 71.24, "FAIL", "NOT_APPLICABLE"),
    ],
)
def test_esr_temperature_scope(low: float, high: float, scope: str, thermal: str) -> None:
    spec = thermal_spec(75)
    entry = spec.requirements[0].model_dump()
    entry["ripple_spectrum"]["thermal"]["esr_temperature_scope"] = {
        "minimum_ambient_c": 50,
        "minimum_esr_c": low,
        "maximum_esr_c": high,
        "basis": "Synthetic ESR characterization",
    }
    spec = type(spec).model_validate({**spec.model_dump(), "requirements": (entry,)})
    checks = component_voltage_rating_checks(spec, netlist())
    assert next(c for c in checks if c.id.endswith("/ripple-esr-temperature-scope")).status == scope
    assert next(c for c in checks if c.id.endswith("/ripple-spectrum-thermal")).status == thermal
    missing = component_voltage_rating_checks(spec, netlist(fault="wrong-part-id"))
    assert (
        next(c for c in missing if c.id.endswith("/ripple-esr-temperature-scope")).status
        == "NOT_APPLICABLE"
    )


def test_esr_temperature_bounds_are_ordered() -> None:
    with pytest.raises(ValidationError, match="bounds must be ordered"):
        CapacitorEsrTemperatureScope(
            minimum_ambient_c=20, minimum_esr_c=80, maximum_esr_c=70, basis="Synthetic"
        )
