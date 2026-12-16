"""Synthetic constant-power hold-up energy controls."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.component_charging_models import CapacitorConstantPowerHoldUp
from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_component_voltage_ratings import netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def constant_power(duration: float) -> CapacitorConstantPowerHoldUp:
    return CapacitorConstantPowerHoldUp(
        minimum_effective_capacitance_f=0.001,
        minimum_initial_voltage_v=10,
        minimum_final_voltage_v=8,
        maximum_load_power_w=2,
        minimum_efficiency=0.8,
        required_duration_s=duration,
        capacitance_basis="Synthetic effective capacitance",
        load_basis="Synthetic constant power",
        voltage_basis="Synthetic voltage window",
        efficiency_basis="Synthetic minimum conversion efficiency",
    )


@pytest.mark.parametrize(("duration", "status"), ((0.0072, "PASS"), (0.00721, "FAIL")))
def test_constant_power_energy(duration, status):
    spec = requirement()
    entry = spec.requirements[0].model_copy(
        update={"constant_power_hold_up": constant_power(duration)}
    )
    spec = spec.model_copy(update={"requirements": (entry,)})
    checks = component_voltage_rating_checks(spec, netlist())
    check = next(c for c in checks if c.id.endswith("/constant-power-hold-up"))
    assert check.status == status
    assert check.observed == pytest.approx(0.0072)
    checks = component_voltage_rating_checks(spec, netlist(fault="wrong-part-id"))
    assert (
        next(c for c in checks if c.id.endswith("/constant-power-hold-up")).status
        == "NOT_APPLICABLE"
    )


def test_constant_power_requires_valid_efficiency_and_voltage_window():
    envelope = constant_power(1)
    for changes in (
        {"minimum_efficiency": 0},
        {"minimum_final_voltage_v": 0},
        {"minimum_efficiency": 1.1},
        {"minimum_final_voltage_v": 10},
    ):
        with pytest.raises(ValidationError):
            CapacitorConstantPowerHoldUp.model_validate({**envelope.model_dump(), **changes})
