"""Parallel output power reduces ideal and series-limited hold-up."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.component_charging_models import CapacitorConstantPowerHoldUp
from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_component_constant_power_hold_up import constant_power
from tests.test_component_voltage_ratings import netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(("extra", "status"), ((0, "PASS"), (2, "FAIL")))
def test_parallel_power_reduces_hold_up(extra, status):
    envelope = CapacitorConstantPowerHoldUp.model_validate(
        {
            **constant_power(0.0072).model_dump(),
            "maximum_parallel_power_w": extra,
            "parallel_power_basis": "Synthetic auxiliary output load",
            "maximum_series_resistance_ohm": 0,
            "series_resistance_basis": "Synthetic series bound",
        }
    )
    spec = requirement()
    entry = spec.requirements[0].model_copy(update={"constant_power_hold_up": envelope})
    spec = spec.model_copy(update={"requirements": (entry,)})
    checks = component_voltage_rating_checks(spec, netlist())
    assert all(
        next(c for c in checks if c.id.endswith("/" + suffix)).status == status
        for suffix in ("constant-power-hold-up", "constant-power-series-hold-up")
    )
    checks = component_voltage_rating_checks(spec, netlist(fault="wrong-part-id"))
    assert (
        next(c for c in checks if c.id.endswith("/constant-power-series-hold-up")).status
        == "NOT_APPLICABLE"
    )


def test_parallel_power_requires_basis():
    with pytest.raises(ValidationError, match="value and basis"):
        CapacitorConstantPowerHoldUp.model_validate(
            {**constant_power(1).model_dump(), "maximum_parallel_power_w": 1}
        )
