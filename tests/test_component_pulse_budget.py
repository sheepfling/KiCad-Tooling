"""Synthetic rectangular pulse power, energy and duration controls."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.component_power_ratings import component_power_rating_checks
from tests.test_component_power_ratings import netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def pulse_spec(duration=0.01, peak=8, energy=0.1):
    spec = requirement()
    entry = spec.requirements[0].model_dump()
    entry["pulse_budget"] = {
        "maximum_pulse_power_w": peak,
        "maximum_pulse_duration_s": duration,
        "rated_pulse_duration_s": 0.01,
        "allowable_pulse_power_w": 10,
        "allowable_pulse_energy_j": energy,
        "rating_basis": "Synthetic rectangular single-pulse rating at stated conditions",
        "pulse_basis": "Synthetic rectangular upper bound",
    }
    return type(spec).model_validate({**spec.model_dump(), "requirements": (entry,)})


@pytest.mark.parametrize(
    "spec,expected",
    (
        (pulse_spec(), ("PASS", "PASS", "PASS")),
        (pulse_spec(peak=8.01, energy=0.2), ("PASS", "FAIL", "PASS")),
        (pulse_spec(energy=0.099), ("PASS", "PASS", "FAIL")),
        (pulse_spec(duration=0.011), ("FAIL", "NOT_APPLICABLE", "NOT_APPLICABLE")),
    ),
)
def test_pulse_limits(spec, expected):
    checks = component_power_rating_checks(spec, netlist())
    by_id = {c.id.rsplit("/", 1)[-1]: c.status for c in checks}
    assert tuple(by_id[f"pulse-{kind}"] for kind in ("duration", "power", "energy")) == expected


def test_pulse_requires_matching_identity_and_positive_ratings():
    spec = pulse_spec()
    checks = component_power_rating_checks(spec, netlist(fault="wrong-part-id"))
    assert all(c.status == "NOT_APPLICABLE" for c in checks if "/pulse-" in c.id)
    budget = spec.requirements[0].pulse_budget
    assert budget is not None
    with pytest.raises(ValidationError):
        type(budget).model_validate({**budget.model_dump(), "rated_pulse_duration_s": 0})
