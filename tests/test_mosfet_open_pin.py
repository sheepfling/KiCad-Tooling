"""Explicit native open pins invalidate MOSFET stress comparisons."""

import pytest

from kicad_tooling.hwrepo.mosfet_stress import mosfet_stress_checks
from tests.test_mosfet_stress import netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(("pin", "role"), (("Q1.1", "drain"), ("Q1.2", "gate"), ("Q1.3", "source")))
def test_open_terminal_suppresses_stress(pin, role):
    observed = netlist().model_copy(update={"unconnected_nets": {"unconnected-test": (pin,)}})
    checks = mosfet_stress_checks(requirement(), observed)
    terminal = next(check for check in checks if check.id.endswith("/pin-" + role))
    assert terminal.status == "FAIL"
    assert "explicitly unconnected" in terminal.detail
    assert any(check.status == "NOT_APPLICABLE" for check in checks)
