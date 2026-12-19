"""Review signal drivers connected to explicitly named supply inputs."""

import pytest

from kicad_tooling.hwrepo.component_power_signal_driver import supply_signal_drivers
from tests.design_lint_fixtures.power_output_groups import supply_signal_netlist

RULE = "component.power_input_on_signal_driver"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id=RULE),
]


def test_signal_driver_on_named_supply_is_reviewed() -> None:
    (finding,) = supply_signal_drivers(supply_signal_netlist())
    assert finding.supply_inputs == ("U1.1",)
    assert finding.signal_drivers == ("U2.1",)


def test_separate_unnamed_and_unreliable_pins_are_quiet() -> None:
    source = supply_signal_netlist()
    assert not supply_signal_drivers(supply_signal_netlist(shared=False))
    assert not supply_signal_drivers(source, ("U2",))
    assert not supply_signal_drivers(source.model_copy(update={"dnp_components": ("U2",)}))
    assert not supply_signal_drivers(source.model_copy(update={"pin_functions": {"U1.1": "Pin_1"}}))
    assert not supply_signal_drivers(
        source.model_copy(update={"unconnected_nets": {"open": ("U2.1",)}})
    )
