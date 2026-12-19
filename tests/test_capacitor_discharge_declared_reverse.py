"""Discharge reverse stress must fit the reviewed reverse envelope."""

import pytest

from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_capacitor_series_sharing import discharge_stack

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(("declared", "expected"), ((2.67, "PASS"), (2.66, "FAIL")))
def test_discharge_declared_reverse(declared: float, expected: str) -> None:
    spec, observed = discharge_stack(4)
    upper, lower = spec.requirements
    upper = upper.model_copy(update={"maximum_expected_reverse_voltage_v": declared})
    spec = spec.model_copy(update={"requirements": (upper, lower)})
    checks = component_voltage_rating_checks(spec, observed)
    check = next(c for c in checks if c.id.endswith("/upper/discharge-declared-reverse"))
    assert check.status == expected and check.observed == pytest.approx((4 + 6) * 2 / 3 - 4)
    withheld = component_voltage_rating_checks(
        spec, observed.model_copy(update={"dnp_components": ("C2",)})
    )
    assert all(
        c.status == "NOT_APPLICABLE"
        for c in withheld
        if c.id.endswith("/discharge-declared-reverse")
    )
