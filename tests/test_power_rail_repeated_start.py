"""Periodic startup budgets include steady demand and each startup excess."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.electrical import power_budget_checks
from kicad_tooling.hwrepo.electrical_simulation_models import PowerRail
from tests.test_power_budget_duration import _analysis
from tests.test_power_rail_startup_energy import _rail

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint, pytest.mark.evidence_lint]


@pytest.mark.parametrize(("limit", "expected"), ((6.15, "PASS"), (6.149, "FAIL")))
def test_repeated_start_average(limit: float, expected: str) -> None:
    # 6 W steady plus 0.15 J excess per one-second period.
    rail = _rail(1).model_copy(
        update={
            "repeated_start_period_s": 1,
            "repeated_start_average_limit_w": limit,
            "repeated_start_basis": "Synthetic periodic envelope",
        }
    )
    result = next(
        c
        for c in power_budget_checks(_analysis(rail))
        if c.id.endswith("/repeated-start-average-power")
    )
    assert result.status == expected
    assert result.observed == pytest.approx(6.15)


def test_repeated_start_requires_complete_scope_and_nonoverlapping_cycles() -> None:
    base = _rail(1).model_dump()
    scope = {
        "repeated_start_period_s": 1,
        "repeated_start_average_limit_w": 10,
        "repeated_start_basis": "Synthetic periodic envelope",
    }
    PowerRail.model_validate(base | scope)
    for change in ({"repeated_start_basis": None}, {"repeated_start_period_s": 0.001}):
        with pytest.raises(ValidationError):
            PowerRail.model_validate(base | scope | change)


@pytest.mark.parametrize(("limit", "expected"), ((0.36, "PASS"), (0.359, "FAIL")))
def test_repeated_energy_includes_partial_cycle(limit: float, expected: str) -> None:
    rail = _rail(1).model_copy(
        update={
            "repeated_start_period_s": 1,
            "repeated_start_average_limit_w": 10,
            "repeated_start_basis": "Synthetic periodic envelope",
            "repeated_start_energy_window_s": 2.005,
            "repeated_start_energy_limit_j": limit,
            "repeated_start_energy_basis": "Synthetic window allowance",
        }
    )
    result = next(
        c
        for c in power_budget_checks(_analysis(rail))
        if c.id.endswith("/repeated-start-excess-energy")
    )
    assert result.status == expected
    assert result.observed == pytest.approx(0.36)


def test_repeated_energy_requires_complete_scope() -> None:
    with pytest.raises(ValidationError):
        PowerRail.model_validate(_rail(1).model_dump() | {"repeated_start_energy_window_s": 2})
