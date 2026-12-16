"""Reviewed voltage derating is bound to the exact native component."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_component_voltage_ratings import netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def derated_spec(stress: float):
    spec = requirement(maximum_expected_voltage_v=stress)
    entry = spec.requirements[0].model_dump()
    entry.update(
        derated_allowable_voltage_v=12.5, voltage_derating_basis="Synthetic temperature curve"
    )
    return type(spec).model_validate({**spec.model_dump(), "requirements": (entry,)})


@pytest.mark.parametrize("stress,status", ((10, "PASS"), (10.01, "FAIL")))
def test_derated_voltage_limit_can_fail_below_working_rating(stress, status):
    checks = component_voltage_rating_checks(derated_spec(stress), netlist())
    by_id = {check.id.rsplit("/", 1)[-1]: check for check in checks}
    assert by_id["utilization"].status == "PASS"
    assert by_id["derated-utilization"].status == status


def test_derating_requires_matching_identity_and_complete_basis():
    spec = derated_spec(10)
    checks = component_voltage_rating_checks(spec, netlist(fault="wrong-part-id"))
    assert (
        next(c for c in checks if c.id.endswith("/derated-utilization")).status == "NOT_APPLICABLE"
    )
    entry = spec.requirements[0]
    for changes in ({"voltage_derating_basis": None}, {"derated_allowable_voltage_v": 17}):
        with pytest.raises(ValidationError):
            type(entry).model_validate({**entry.model_dump(), **changes})
