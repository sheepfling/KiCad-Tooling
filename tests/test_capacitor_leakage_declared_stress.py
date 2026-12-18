"""Leakage-adjusted bounds must fit declared capacitor stress."""

import pytest

from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_capacitor_dc_balancing import leakage_screen_stack

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(("declared", "expected"), ((16.08, "PASS"), (16.07, "FAIL")))
def test_leakage_declared_stress(declared: float, expected: str) -> None:
    spec, observed = leakage_screen_stack(0.0004)
    upper, lower = spec.requirements
    upper = upper.model_copy(update={"maximum_expected_voltage_v": declared})
    spec = spec.model_copy(update={"requirements": (upper, lower)})
    checks = component_voltage_rating_checks(spec, observed)
    check = next(c for c in checks if c.id.endswith("/upper/leakage-declared-stress"))
    assert check.status == expected and check.observed == pytest.approx(16.08)
    missing = observed.model_copy(update={"dnp_components": ("R1",)})
    withheld = component_voltage_rating_checks(spec, missing)
    assert all(
        c.status == "NOT_APPLICABLE" for c in withheld if c.id.endswith("/leakage-declared-stress")
    )
