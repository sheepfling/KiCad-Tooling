"""Synthetic RMS ripple-current controls for exact mapped components."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_component_voltage_ratings import netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def ripple_spec(stress: float):
    spec = requirement()
    entry = spec.requirements[0].model_dump()
    entry.update(
        ripple_allowable_current_a_rms=1.25,
        maximum_expected_ripple_current_a_rms=stress,
        ripple_current_basis="Synthetic RMS operating envelope",
        ripple_rating_source="Synthetic capacitor ripple table",
        ripple_rating_conditions="Synthetic frequency and temperature",
    )
    return type(spec).model_validate({**spec.model_dump(), "requirements": (entry,)})


@pytest.mark.parametrize("stress,status", ((1, "PASS"), (1.01, "FAIL")))
def test_ripple_current_boundary(stress, status):
    checks = component_voltage_rating_checks(ripple_spec(stress), netlist())
    assert next(c for c in checks if c.id.endswith("/ripple-current")).status == status


def test_ripple_requires_exact_part_and_complete_rating():
    spec = ripple_spec(1)
    checks = component_voltage_rating_checks(spec, netlist(fault="wrong-part-id"))
    assert next(c for c in checks if c.id.endswith("/ripple-current")).status == "NOT_APPLICABLE"
    entry = spec.requirements[0]
    with pytest.raises(ValidationError, match="Ripple current review"):
        type(entry).model_validate({**entry.model_dump(), "ripple_rating_source": None})
