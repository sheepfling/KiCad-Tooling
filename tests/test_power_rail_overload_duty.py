"""Periodic overload duty uses the duration actually above the watt limit."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.electrical import power_budget_checks
from kicad_tooling.hwrepo.electrical_simulation_models import PowerRail
from tests.test_power_budget_duration import _analysis
from tests.test_power_rail_startup_energy import _rail

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint, pytest.mark.evidence_lint]


@pytest.mark.parametrize(("limit", "expected"), ((0.02, "PASS"), (0.019, "FAIL")))
def test_overload_duty_boundary(limit: float, expected: str) -> None:
    rail = _rail(1).model_copy(
        update={
            "repeated_start_period_s": 1,
            "repeated_start_overload_duty_limit": limit,
            "repeated_start_overload_duty_basis": "Synthetic duty rating",
        }
    )
    result = next(
        c
        for c in power_budget_checks(_analysis(rail))
        if c.id.endswith("/repeated-start-overload-duty")
    )
    assert result.status == expected
    assert result.observed == pytest.approx(0.02)


def test_duty_requires_a_valid_fraction_and_basis() -> None:
    base = _rail(1).model_dump() | {"repeated_start_period_s": 1}
    for limit, basis in ((1.01, "Synthetic"), (0.5, None)):
        with pytest.raises(ValidationError):
            PowerRail.model_validate(
                base
                | {
                    "repeated_start_overload_duty_limit": limit,
                    "repeated_start_overload_duty_basis": basis,
                }
            )
