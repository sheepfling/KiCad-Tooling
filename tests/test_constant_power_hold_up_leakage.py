"""Bound constant-power hold-up with voltage-dependent leakage."""

import math

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.component_charging_models import CapacitorConstantPowerHoldUp
from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_component_constant_power_hold_up import constant_power
from tests.test_component_voltage_ratings import netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(("duration", "status"), ((0.0054, "PASS"), (0.0055, "FAIL")))
def test_constant_power_leakage(duration: float, status: str) -> None:
    envelope = constant_power(duration).model_copy(
        update={"maximum_leakage_conductance_s": 0.01, "leakage_conductance_basis": "Synthetic"}
    )
    spec = requirement()
    entry = spec.requirements[0].model_copy(update={"constant_power_hold_up": envelope})
    checks = component_voltage_rating_checks(
        spec.model_copy(update={"requirements": (entry,)}), netlist()
    )
    check = next(c for c in checks if c.id.endswith("/constant-power-hold-up"))
    assert check.observed == pytest.approx(0.05 * math.log(3.5 / 3.14))
    assert check.status == status


def test_constant_power_leakage_requires_supported_scope() -> None:
    envelope = constant_power(1)
    for change in (
        {"maximum_leakage_conductance_s": 0.01},
        {
            "maximum_leakage_conductance_s": 0.01,
            "leakage_conductance_basis": "Synthetic",
            "maximum_series_resistance_ohm": 0,
            "series_resistance_basis": "Synthetic",
        },
    ):
        with pytest.raises(ValidationError):
            CapacitorConstantPowerHoldUp.model_validate({**envelope.model_dump(), **change})
