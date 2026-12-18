"""Single-short voltage must fit the declared forward stress."""

import pytest

from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_capacitor_series_sharing import single_short_stack

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(("declared", "expected"), ((19.2, "PASS"), (19.1, "FAIL")))
def test_short_declared_stress(declared: float, expected: str) -> None:
    spec, observed = single_short_stack(24)
    upper, lower = spec.requirements
    upper = upper.model_copy(update={"maximum_expected_voltage_v": declared})
    spec = spec.model_copy(update={"requirements": (upper, lower)})
    checks = component_voltage_rating_checks(spec, observed)
    check = next(c for c in checks if c.id.endswith("/upper/single-short-declared-stress"))
    assert check.status == expected and check.observed == 19.2
    missing = observed.model_copy(update={"dnp_components": ("C2",)})
    withheld = component_voltage_rating_checks(spec, missing)
    assert all(
        c.status == "NOT_APPLICABLE"
        for c in withheld
        if c.id.endswith("/single-short-declared-stress")
    )
