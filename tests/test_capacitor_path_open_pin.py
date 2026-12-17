"""Mapped capacitor paths reject conflicting native open-pin evidence."""

import pytest

from tests.test_capacitor_discharge_path import discharge_path_netlist, path_checks
from tests.test_capacitor_rc_charge_path import charge_path_checks, charge_path_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


@pytest.mark.parametrize("kind", ("charge", "discharge"))
def test_open_resistor_pin_suppresses_timing(kind):
    observed = charge_path_netlist() if kind == "charge" else discharge_path_netlist()
    observed = observed.model_copy(update={"unconnected_nets": {"unconnected-test": ("R1.2",)}})
    checks = charge_path_checks(observed) if kind == "charge" else path_checks(observed)
    path = "rc-charge-path" if kind == "charge" else "discharge-path"
    duration = "rc-charge-time" if kind == "charge" else "discharge-time"
    assert next(c for c in checks if c.id.endswith("/" + path)).status == "FAIL"
    assert next(c for c in checks if c.id.endswith("/" + duration)).status == "NOT_APPLICABLE"
