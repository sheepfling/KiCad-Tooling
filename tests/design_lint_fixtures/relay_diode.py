"""Synthetic relay coil and diode polarity."""

from tests.design_lint_fixtures.relay_coil import relay_coil_netlist


def relay_diode_netlist(*, reversed_diode=True):
    observed = relay_coil_netlist(diode=True)
    high = ("K1.A1", "D1.2" if reversed_diode else "D1.1")
    low = ("K1.A2", "D1.1" if reversed_diode else "D1.2")
    return observed.model_copy(update={"nets": {"+12V": high, "GND": low}})
