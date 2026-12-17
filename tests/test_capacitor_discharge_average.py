"""Synthetic repeated-discharge average power limits."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_capacitor_discharge_path import discharge_path_netlist, discharge_resistor
from tests.test_capacitor_discharge_stress import discharge_stress
from tests.test_capacitor_discharge_time import discharge_envelope
from tests.test_component_voltage_ratings import requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def average_stress(limit=0.025):
    return discharge_stress().model_copy(
        update={
            "minimum_repetition_period_s": 2,
            "allowable_average_power_w": limit,
            "repetition_basis": "Synthetic minimum period",
            "average_power_basis": "Synthetic average power allowance",
        }
    )


def average_check(limit, *, dnp=False):
    spec = requirement()
    envelope = discharge_envelope().model_copy(
        update={
            "resistor": discharge_resistor(),
            "stress": average_stress(limit),
        }
    )
    entry = spec.requirements[0].model_copy(update={"discharge_time": envelope})
    observed = discharge_path_netlist()
    if dnp:
        observed = observed.model_copy(update={"dnp_components": ("R1",)})
    checks = component_voltage_rating_checks(
        spec.model_copy(update={"requirements": (entry,)}), observed
    )
    return next(c for c in checks if c.id.endswith("/discharge-average-power"))


@pytest.mark.parametrize(("limit", "status"), ((0.025, "PASS"), (0.0249, "FAIL")))
def test_average_power_boundary(limit, status):
    check = average_check(limit)
    assert check.status == status
    assert check.observed == pytest.approx(0.025)
    assert check.unit == "W"


def test_average_requires_path_and_complete_basis():
    assert average_check(0.025, dnp=True).status == "NOT_APPLICABLE"
    stress = discharge_stress()
    with pytest.raises(ValidationError, match="both bases"):
        type(stress).model_validate({**stress.model_dump(), "minimum_repetition_period_s": 2})
