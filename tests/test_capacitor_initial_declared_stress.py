"""Precharge-adjusted bounds must fit declared forward stress."""

import pytest

from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_capacitor_series_sharing import initial_voltage_stack

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(("declared", "expected"), ((15.34, "PASS"), (15.33, "FAIL")))
def test_initial_declared_stress(declared: float, expected: str) -> None:
    spec, observed = initial_voltage_stack(21)
    upper, lower = spec.requirements
    upper = upper.model_copy(update={"maximum_expected_voltage_v": declared})
    spec = spec.model_copy(update={"requirements": (upper, lower)})
    checks = component_voltage_rating_checks(spec, observed)
    check = next(c for c in checks if c.id.endswith("/upper/initial-declared-stress"))
    assert check.status == expected and check.observed == pytest.approx(6 + (24 - 6 - 4) * 2 / 3)
    missing = observed.model_copy(update={"dnp_components": ("C2",)})
    withheld = component_voltage_rating_checks(spec, missing)
    assert all(
        c.status == "NOT_APPLICABLE" for c in withheld if c.id.endswith("/initial-declared-stress")
    )
