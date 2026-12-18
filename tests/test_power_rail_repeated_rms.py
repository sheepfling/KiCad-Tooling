"""RMS screening integrates simultaneous current before squaring."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.electrical import power_budget_checks
from kicad_tooling.hwrepo.electrical_simulation_models import PowerRail
from tests.test_power_budget_duration import _analysis
from tests.test_power_rail_startup_energy import _rail

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint, pytest.mark.evidence_lint]


@pytest.mark.parametrize(("limit", "expected"), ((1.05, "PASS"), (1.04, "FAIL")))
def test_periodic_mean_square(limit: float, expected: str) -> None:
    rail = _rail(1).model_copy(
        update={
            "repeated_start_period_s": 1,
            "repeated_start_average_limit_w": 10,
            "repeated_start_basis": "Synthetic periodic envelope",
            "repeated_start_rms_limit_a": limit,
            "repeated_start_rms_basis": "Synthetic conductor RMS rating",
        }
    )
    result = next(
        c
        for c in power_budget_checks(_analysis(rail))
        if c.id.endswith("/repeated-start-rms-current")
    )
    assert result.status == expected
    assert result.observed == pytest.approx(1.0925)
    with pytest.raises(ValidationError):
        PowerRail.model_validate(rail.model_dump() | {"repeated_start_rms_basis": None})


def test_rms_can_be_reviewed_without_average_power() -> None:
    rail = PowerRail.model_validate(
        _rail(1).model_dump()
        | {
            "maximum_power_voltage_v": None,
            "peak_limit_w": None,
            "continuous_limit_w": None,
            "power_limit_basis": None,
            "startup_excess_energy_limit_j": None,
            "startup_excess_energy_basis": None,
            "repeated_start_period_s": 1,
            "repeated_start_rms_limit_a": 1.05,
            "repeated_start_rms_basis": "Synthetic RMS rating",
        }
    )
    assert any(
        c.id.endswith("/repeated-start-rms-current") for c in power_budget_checks(_analysis(rail))
    )
