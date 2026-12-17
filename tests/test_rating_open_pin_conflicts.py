"""Explicit native open pins invalidate otherwise matching rating evidence."""

import pytest

from kicad_tooling.hwrepo.component_power_ratings import component_power_rating_checks
from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests import test_component_power_ratings as power
from tests import test_component_voltage_ratings as voltage

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


@pytest.mark.parametrize("kind", ("power", "voltage"))
def test_explicit_open_pin_overrides_matching_net(kind):
    if kind == "power":
        observed, spec, evaluate, pin = (
            power.netlist(),
            power.requirement(),
            component_power_rating_checks,
            "R1.2",
        )
    else:
        observed, spec, evaluate, pin = (
            voltage.netlist(),
            voltage.requirement(),
            component_voltage_rating_checks,
            "C1.2",
        )
    observed = observed.model_copy(update={"unconnected_nets": {"unconnected-test": (pin,)}})
    checks = evaluate(spec, observed)
    check = next(item for item in checks if item.id.endswith("/pin-2"))
    assert check.status == "FAIL"
    assert "explicitly unconnected" in check.detail
    assert any(item.status == "NOT_APPLICABLE" for item in checks)
