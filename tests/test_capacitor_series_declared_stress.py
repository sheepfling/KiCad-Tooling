"""Calculated series stress must fit each member's declared envelope."""

import pytest

from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_capacitor_series_sharing import series_netlist, series_spec

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(("declared", "expected"), ((16, "PASS"), (15.99, "FAIL")))
def test_series_member_declared_stress(declared: float, expected: str) -> None:
    spec = series_spec(24)
    upper, lower = spec.requirements
    upper = upper.model_copy(update={"maximum_expected_voltage_v": declared})
    spec = spec.model_copy(update={"requirements": (upper, lower)})
    checks = component_voltage_rating_checks(spec, series_netlist())
    check = next(c for c in checks if c.id == "capacitor-series/stack/upper/declared-stress")
    assert check.status == expected and check.observed == 16
    missing = component_voltage_rating_checks(
        spec, series_netlist().model_copy(update={"dnp_components": ("C2",)})
    )
    assert all(c.status == "NOT_APPLICABLE" for c in missing if c.id.endswith("/declared-stress"))
