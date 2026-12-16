"""Voltage stress must not inherit changed native terminal functions."""

import pytest

from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_component_voltage_ratings import netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(
    "functions,expected",
    (
        ({"C1.1": "+", "C1.2": "-"}, "PASS"),
        ({"C1.1": "-", "C1.2": "+"}, "FAIL"),
        ({"C1.1": "+"}, "FAIL"),
    ),
)
def test_authored_functions_bind_voltage_stress(functions, expected):
    spec = requirement()
    entry = spec.requirements[0].model_copy(update={"expected_pin_functions": ("+", "-")})
    observed = netlist().model_copy(update={"pin_functions": functions})
    checks = {
        check.id.rsplit("/", 1)[-1]: check
        for check in component_voltage_rating_checks(
            spec.model_copy(update={"requirements": (entry,)}), observed
        )
    }
    assert checks["utilization"].status == ("PASS" if expected == "PASS" else "NOT_APPLICABLE")
    assert all(checks[f"pin-{index}-function"].status == "PASS" for index in (1, 2)) == (
        expected == "PASS"
    )


def test_unset_functions_preserve_legacy_results():
    checks = component_voltage_rating_checks(requirement(), netlist())
    assert not any(check.id.endswith("-function") for check in checks)
    assert all(check.status == "PASS" for check in checks)
