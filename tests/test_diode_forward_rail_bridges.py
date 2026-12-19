"""Review forward-oriented diodes across explicit named rails."""

import pytest

from kicad_tooling.hwrepo.component_diode_forward_rail_bridges import diode_forward_rail_bridges
from tests.design_lint_fixtures.diode_rail_orientation import netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id="component.diode_forward_rail_bridge"),
]


def test_forward_diode_is_reviewed() -> None:
    (finding,) = diode_forward_rail_bridges(netlist(anode_net="+5V", cathode_net="GND"))
    assert (finding.anode, finding.cathode) == ("D1.2", "D1.1")
    assert finding.anode_voltage > finding.cathode_voltage


@pytest.mark.parametrize("anode,cathode", [("GND", "+5V"), ("+3V3", "3.3V"), ("SIGNAL", "+5V")])
def test_reverse_or_unknown_is_quiet(anode: str, cathode: str) -> None:
    assert not diode_forward_rail_bridges(netlist(anode_net=anode, cathode_net=cathode))


def test_unfitted_or_unsupported_diodes_are_quiet() -> None:
    assert not diode_forward_rail_bridges(netlist(anode_net="+5V", cathode_net="GND", dnp=("D1",)))
    assert not diode_forward_rail_bridges(
        netlist(anode_net="+5V", cathode_net="GND", symbol="Device:D_Zener")
    )
