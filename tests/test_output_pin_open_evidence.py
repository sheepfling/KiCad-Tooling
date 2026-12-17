"""Open native output pins cannot establish a direct-drive peer."""

import pytest

from kicad_tooling.hwrepo.component_pin_types import fitted_output_pins_on_net
from tests.design_lint_fixtures.mosfet_gate_direct_drive import netlist
from tests.test_mosfet_gate_direct_drive import findings, lint

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint]


def test_open_driver_is_excluded_from_direct_drive_review():
    observed = netlist()
    assert fitted_output_pins_on_net(observed, "GATE") == (("U1.1", "output"),)
    observed = observed.model_copy(update={"unconnected_nets": {"unconnected-test": ("U1.1",)}})
    assert fitted_output_pins_on_net(observed, "GATE") == ()
    assert not findings(lint(observed))


def test_open_gate_cannot_support_direct_drive_review():
    observed = netlist().model_copy(update={"unconnected_nets": {"unconnected-test": ("Q1.2",)}})
    assert not findings(lint(observed))
