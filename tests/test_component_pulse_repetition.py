"""Repeated pulses require an applicable reviewed rating period."""

import pytest

from kicad_tooling.hwrepo.component_power_ratings import component_power_rating_checks
from kicad_tooling.hwrepo.component_rating_models import ComponentPowerRatingAnalysis
from tests.test_component_power_ratings import netlist
from tests.test_component_pulse_budget import pulse_spec

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def repetition_spec(rated: float | None) -> ComponentPowerRatingAnalysis:
    spec = pulse_spec()
    entry = spec.requirements[0].model_dump()
    entry["pulse_budget"].update(
        maximum_pulse_power_w=0.08,
        minimum_repetition_period_s=0.02,
        rated_minimum_repetition_period_s=rated,
        repetition_basis="Synthetic repeated pulse conditions",
    )
    return type(spec).model_validate({**spec.model_dump(), "requirements": (entry,)})


@pytest.mark.parametrize("rated,expected", ((None, "FAIL"), (0.02, "PASS"), (0.021, "FAIL")))
def test_pulse_repetition_scope(rated: float | None, expected: str) -> None:
    spec = repetition_spec(rated)
    checks = component_power_rating_checks(spec, netlist())
    assert next(c for c in checks if c.id.endswith("/pulse-repetition")).status == expected
    unmatched = component_power_rating_checks(spec, netlist(fault="wrong-part-id"))
    assert (
        next(c for c in unmatched if c.id.endswith("/pulse-repetition")).status == "NOT_APPLICABLE"
    )
