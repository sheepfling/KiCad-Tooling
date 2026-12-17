"""Native open evidence takes precedence over split-supply assignments."""

import pytest

from kicad_tooling.hwrepo.component_power_input_domains import (
    same_voltage_power_inputs_on_different_nets,
)
from tests.design_lint_fixtures.same_voltage_power_inputs import same_voltage_power_input_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id="component.same_voltage_power_inputs_split"),
]


@pytest.mark.parametrize("pin", ("u1.1", "U1.2"))
def test_native_open_supply_cannot_establish_split_domains(pin: str) -> None:
    observed = same_voltage_power_input_netlist().model_copy(
        update={"unconnected_nets": {"open": (pin,)}}
    )
    assert same_voltage_power_inputs_on_different_nets(observed) == ()


def test_unrelated_open_pin_preserves_split_supply_review() -> None:
    observed = same_voltage_power_input_netlist().model_copy(
        update={"unconnected_nets": {"open": ("J9.1",)}}
    )
    assert len(same_voltage_power_inputs_on_different_nets(observed)) == 1
