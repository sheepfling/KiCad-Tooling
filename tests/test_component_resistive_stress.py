"""Synthetic consistency checks for reviewed resistive power envelopes."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.component_power_ratings import component_power_rating_checks
from tests.test_component_power_ratings import netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def resistive_spec(power: float):
    spec = requirement(maximum_expected_power_w=power)
    entry = spec.requirements[0].model_dump()
    entry["resistive_stress"] = {
        "maximum_current_a_rms": 0.2,
        "maximum_resistance_ohm": 2.5,
        "current_basis": "Synthetic RMS current envelope",
        "resistance_basis": "Synthetic tolerance and temperature upper bound",
    }
    return type(spec).model_validate({**spec.model_dump(), "requirements": (entry,)})


@pytest.mark.parametrize("power,status", ((0.1, "PASS"), (0.099, "FAIL")))
def test_declared_power_covers_resistive_bound(power, status):
    checks = component_power_rating_checks(resistive_spec(power), netlist())
    result = next(c for c in checks if c.id.endswith("/resistive-stress"))
    assert result.status == status
    assert result.observed == 0.1


def test_resistive_bound_requires_exact_identity_and_complete_basis():
    spec = resistive_spec(0.1)
    checks = component_power_rating_checks(spec, netlist(fault="wrong-part-id"))
    assert next(c for c in checks if c.id.endswith("/resistive-stress")).status == "NOT_APPLICABLE"
    stress = spec.requirements[0].resistive_stress
    assert stress is not None
    for changes in (
        {"maximum_resistance_ohm": 0},
        {"current_basis": ""},
        {"maximum_current_a_rms": float("nan")},
    ):
        with pytest.raises(ValidationError):
            type(stress).model_validate({**stress.model_dump(), **changes})
