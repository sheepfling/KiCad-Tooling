"""Reviewed startup charge includes each load's positive excess."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.electrical import power_budget_checks
from kicad_tooling.hwrepo.electrical_simulation_models import PowerRail
from tests.test_power_budget_duration import _analysis
from tests.test_power_rail_startup_energy import _rail

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint, pytest.mark.evidence_lint]


@pytest.mark.parametrize(("limit", "expected"), ((0.025, "PASS"), (0.0249, "FAIL")))
def test_startup_charge_boundary(limit: float, expected: str) -> None:
    rail = _rail(1).model_copy(
        update={
            "startup_excess_charge_limit_c": limit,
            "startup_excess_charge_basis": "Synthetic source charge allowance",
        }
    )
    result = next(
        c for c in power_budget_checks(_analysis(rail)) if c.id.endswith("/startup-excess-charge")
    )
    assert result.status == expected
    assert result.observed == pytest.approx(0.025)
    with pytest.raises(ValidationError):
        PowerRail.model_validate(rail.model_dump() | {"startup_excess_charge_basis": None})
