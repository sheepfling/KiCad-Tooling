"""Review low-value resistors between named rails and ground."""

import pytest

from kicad_tooling.hwrepo.component_low_resistance_ground_bridges import (
    low_resistance_ground_bridges,
)
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.test_two_pin_passive_open import passive_open_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id="component.low_resistance_ground_bridge"),
]


def fixture(value: str, second: str) -> NetlistContract:
    source = passive_open_netlist(state="connected")
    component = source.components["R1"].model_copy(update={"value": value})
    return source.model_copy(
        update={"components": {"R1": component}, "nets": {"+3V3": ("R1.1",), second: ("R1.2",)}}
    )


@pytest.mark.parametrize("value", ("1R", "10R", "0R1"))
def test_low_resistance_ground_is_reviewed(value: str) -> None:
    (item,) = low_resistance_ground_bridges(fixture(value, "GND"))
    assert item.nets == ("+3V3", "GND")


@pytest.mark.parametrize(
    "value,second", (("0R", "GND"), ("10.01R", "GND"), ("1R", "+5V"), ("1R", "SIGNAL"))
)
def test_outside_ground_screen_is_quiet(value: str, second: str) -> None:
    assert not low_resistance_ground_bridges(fixture(value, second))
