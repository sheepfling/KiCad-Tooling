"""Single-pulse thermal impedance scope and temperature controls."""

import pytest

from kicad_tooling.hwrepo.component_power_ratings import component_power_rating_checks
from kicad_tooling.hwrepo.component_transient_thermal_models import ComponentTransientThermal
from tests.test_component_power_ratings import netlist, requirement
from tests.test_component_pulse_repetition import repetition_spec

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def thermal() -> ComponentTransientThermal:
    return ComponentTransientThermal(
        initial_component_temperature_c=50,
        maximum_component_temperature_c=70,
        maximum_pulse_power_w=2,
        maximum_pulse_duration_s=0.01,
        impedance_valid_duration_s=0.01,
        maximum_thermal_impedance_c_per_w=10,
        pulse_basis="Synthetic single rectangular pulse",
        impedance_basis="Synthetic mounted transient impedance upper bound",
        initial_temperature_basis="Synthetic initial body temperature",
    )


@pytest.mark.parametrize("limit,status", ((70, "PASS"), (69.99, "FAIL")))
def test_transient_temperature(limit: float, status: str) -> None:
    spec = requirement()
    entry = spec.requirements[0].model_copy(
        update={
            "transient_thermal": thermal().model_copy(
                update={"maximum_component_temperature_c": limit}
            )
        }
    )
    spec = spec.model_copy(update={"requirements": (entry,)})
    checks = component_power_rating_checks(spec, netlist())
    result = next(c for c in checks if c.id.endswith("/transient-thermal"))
    assert result.status == status and result.observed == 70
    bad = component_power_rating_checks(spec, netlist(fault="wrong-part-id"))
    assert next(c for c in bad if c.id.endswith("/transient-thermal")).status == "NOT_APPLICABLE"


def test_single_pulse_impedance_rejects_repetition_and_excess_duration() -> None:
    for spec, bounds in (
        (repetition_spec(0.02), thermal()),
        (requirement(), thermal().model_copy(update={"impedance_valid_duration_s": 0.009})),
    ):
        entry = spec.requirements[0].model_copy(update={"transient_thermal": bounds})
        checks = component_power_rating_checks(
            spec.model_copy(update={"requirements": (entry,)}), netlist()
        )
        assert next(c for c in checks if c.id.endswith("/transient-thermal-scope")).status == "FAIL"
        assert (
            next(c for c in checks if c.id.endswith("/transient-thermal")).status
            == "NOT_APPLICABLE"
        )
