"""Reviewed rail excess-energy budgets integrate simultaneous startup loads."""

from fractions import Fraction

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.electrical import power_budget_checks
from kicad_tooling.hwrepo.electrical_simulation_models import PowerLoad, PowerRail
from kicad_tooling.hwrepo.power_startup_envelope import (
    finite_power_measure,
    startup_excess_endpoints,
)
from tests.test_power_budget_duration import _analysis
from tests.test_power_rail_watt_limits import rail

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint, pytest.mark.evidence_lint]


def _rail(limit: float) -> PowerRail:
    return PowerRail.model_validate(
        {
            **rail().model_dump(),
            "continuous_limit_w": 6,
            "startup_excess_energy_limit_j": limit,
            "startup_excess_energy_basis": "Synthetic excess above continuous power",
            "loads": (
                PowerLoad(id="a", basis="Synthetic", steady_a=0.5, startup_a=2, startup_s=0.01),
                PowerLoad(id="b", basis="Synthetic", steady_a=0.5, startup_a=1, startup_s=0.02),
            ),
        }
    )


@pytest.mark.parametrize(("limit", "expected"), ((0.15, "PASS"), (0.149, "FAIL")))
def test_energy_integrates_each_interval(limit: float, expected: str) -> None:
    checks = power_budget_checks(_analysis(_rail(limit)))
    result = next(item for item in checks if item.id.endswith("/startup-excess-energy"))
    assert result.status == expected
    assert result.observed == pytest.approx(0.15)


def test_continuous_overload_is_unbounded() -> None:
    configured = _rail(100).model_copy(update={"continuous_limit_w": 5})
    result = next(
        item
        for item in power_budget_checks(_analysis(configured))
        if item.id.endswith("/startup-excess-energy")
    )
    assert result.status == "FAIL" and result.observed is None


def test_equal_endpoints_are_grouped_without_counting_steady_loads() -> None:
    rail = _rail(1).model_copy(
        update={
            "loads": (
                PowerLoad(id="a", basis="Synthetic", steady_a=1, startup_a=2, startup_s=0.1),
                PowerLoad(id="b", basis="Synthetic", steady_a=1, startup_a=3, startup_s=0.1),
                PowerLoad(id="c", basis="Synthetic", steady_a=1, startup_a=1, startup_s=0.2),
            )
        }
    )
    assert startup_excess_endpoints(rail) == {Fraction("0.1"): Fraction(3)}


def test_steady_current_overload_has_unbounded_duration() -> None:
    rail = _rail(1).model_copy(update={"continuous_limit_a": 0.5})
    result = next(
        c for c in power_budget_checks(_analysis(rail)) if c.id.endswith("/startup-duration")
    )
    assert result.status == "FAIL"
    assert result.observed is None
    assert "unbounded" in result.detail


def test_report_measure_distinguishes_zero_from_out_of_range() -> None:
    assert finite_power_measure(Fraction(0)) == 0
    assert finite_power_measure(Fraction(1, 10**400)) is None
    assert finite_power_measure(Fraction(10**400)) is None
    assert finite_power_measure(Fraction(1, 8)) == 0.125


@pytest.mark.parametrize(
    "change", ({"startup_excess_energy_basis": None}, {"continuous_limit_w": None})
)
def test_energy_requires_reviewed_continuous_limit(change: dict) -> None:
    with pytest.raises(ValidationError):
        PowerRail.model_validate(_rail(1).model_dump() | change)
