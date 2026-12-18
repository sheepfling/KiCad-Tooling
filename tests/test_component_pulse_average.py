"""Synthetic repetitive pulse average-power consistency controls."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.component_power_ratings import component_power_rating_checks
from tests.test_component_power_ratings import netlist
from tests.test_component_pulse_budget import pulse_spec

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def average_spec(period: float):
    spec = pulse_spec()
    entry = spec.requirements[0].model_dump()
    entry["pulse_budget"].update(
        minimum_repetition_period_s=period,
        rated_minimum_repetition_period_s=0.02,
        repetition_basis="Synthetic minimum period",
    )
    return type(spec).model_validate({**spec.model_dump(), "requirements": (entry,)})


@pytest.mark.parametrize("period,status", ((0.8, "PASS"), (0.79, "FAIL")))
def test_average_power_covers_repetitive_pulses(period, status):
    checks = component_power_rating_checks(average_spec(period), netlist())
    result = next(c for c in checks if c.id.endswith("/pulse-average"))
    assert result.status == status


def test_average_requires_matching_identity_and_valid_period():
    spec = average_spec(0.8)
    checks = component_power_rating_checks(spec, netlist(fault="wrong-part-id"))
    assert next(c for c in checks if c.id.endswith("/pulse-average")).status == "NOT_APPLICABLE"
    pulse = spec.requirements[0].pulse_budget
    assert pulse is not None
    for changes in ({"minimum_repetition_period_s": 0.009}, {"repetition_basis": None}):
        with pytest.raises(ValidationError):
            type(pulse).model_validate({**pulse.model_dump(), **changes})
