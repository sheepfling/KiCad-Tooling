"""Synthetic peak-voltage limits for a mapped discharge resistor."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_capacitor_discharge_path import discharge_path_netlist, discharge_resistor
from tests.test_capacitor_discharge_stress import discharge_stress
from tests.test_capacitor_discharge_time import discharge_envelope
from tests.test_component_voltage_ratings import requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def voltage_stress(limit=10):
    return discharge_stress().model_copy(
        update={
            "allowable_peak_voltage_v": limit,
            "voltage_basis": "Synthetic pulse voltage rating",
        }
    )


def voltage_check(limit, *, dnp=False):
    spec = requirement()
    envelope = discharge_envelope().model_copy(
        update={
            "resistor": discharge_resistor(),
            "stress": voltage_stress(limit),
        }
    )
    entry = spec.requirements[0].model_copy(update={"discharge_time": envelope})
    observed = discharge_path_netlist()
    if dnp:
        observed = observed.model_copy(update={"dnp_components": ("R1",)})
    checks = component_voltage_rating_checks(
        spec.model_copy(update={"requirements": (entry,)}), observed
    )
    return next(c for c in checks if c.id.endswith("/discharge-peak-voltage"))


@pytest.mark.parametrize(("limit", "status"), ((10, "PASS"), (9.9, "FAIL")))
def test_peak_voltage_boundary(limit, status):
    check = voltage_check(limit)
    assert check.status == status
    assert check.observed == 10
    assert check.unit == "V"


def test_voltage_requires_path_and_basis():
    assert voltage_check(10, dnp=True).status == "NOT_APPLICABLE"
    stress = discharge_stress()
    with pytest.raises(ValidationError, match="basis"):
        type(stress).model_validate({**stress.model_dump(), "allowable_peak_voltage_v": 10})
