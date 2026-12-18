"""Periodic thermal scope includes reviewed minimum recovery time."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.component_power_ratings import component_power_rating_checks
from kicad_tooling.hwrepo.component_transient_thermal_models import ComponentPeriodicThermal
from tests.test_component_power_ratings import netlist
from tests.test_component_pulse_repetition import repetition_spec
from tests.test_component_transient_thermal import thermal

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(("period", "expected"), ((0.02, "PASS"), (0.0199, "FAIL")))
def test_periodic_off_time_scope(period: float, expected: str) -> None:
    spec = repetition_spec(period)
    pulse = spec.requirements[0].pulse_budget
    assert pulse is not None
    periodic = ComponentPeriodicThermal(
        minimum_valid_period_s=0.01,
        maximum_valid_duration_s=0.01,
        maximum_peak_impedance_c_per_w=10,
        basis="Synthetic periodic impedance",
        minimum_valid_off_time_s=0.01,
        off_time_basis="Synthetic recovery interval",
    )
    entry = spec.requirements[0].model_copy(
        update={
            "transient_thermal": thermal().model_copy(update={"periodic": periodic}),
            "pulse_budget": pulse.model_copy(update={"minimum_repetition_period_s": period}),
        }
    )
    checks = component_power_rating_checks(
        spec.model_copy(update={"requirements": (entry,)}), netlist()
    )
    assert next(c for c in checks if c.id.endswith("/transient-thermal-scope")).status == expected
    assert next(c for c in checks if c.id.endswith("/transient-thermal")).status == (
        "PASS" if expected == "PASS" else "NOT_APPLICABLE"
    )
    with pytest.raises(ValidationError):
        ComponentPeriodicThermal.model_validate(periodic.model_dump() | {"off_time_basis": None})
