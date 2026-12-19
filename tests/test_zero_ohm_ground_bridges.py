"""Review zero-ohm links between voltage-labelled rails and ground."""

import pytest

from kicad_tooling.hwrepo.component_zero_ohm_ground_bridges import zero_ohm_ground_bridges
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.test_two_pin_passive_open import passive_open_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id="component.zero_ohm_ground_bridge"),
]


def ground_bridge_fixture(value: str = "0R", second: str = "GND") -> NetlistContract:
    source = passive_open_netlist(state="connected")
    component = source.components["R1"].model_copy(update={"value": value})
    return source.model_copy(
        update={"components": {"R1": component}, "nets": {"+3V3": ("R1.1",), second: ("R1.2",)}}
    )


def test_zero_ohm_ground_bridge_is_reviewed() -> None:
    (item,) = zero_ohm_ground_bridges(ground_bridge_fixture())
    assert tuple(str(v) for v in item.nominal_voltages) == ("3.3", "0")


@pytest.mark.parametrize(("value", "second"), (("10k", "GND"), ("0R", "+5V"), ("0R", "SIGNAL")))
def test_other_resistors_or_labels_are_quiet(value: str, second: str) -> None:
    assert not zero_ohm_ground_bridges(ground_bridge_fixture(value, second))


def test_zero_volt_and_negative_rail_are_reviewed() -> None:
    source = ground_bridge_fixture(second="0V")
    source = source.model_copy(update={"nets": {"0V": ("R1.1",), "-5V": ("R1.2",)}})
    (item,) = zero_ohm_ground_bridges(source)
    assert tuple(str(v) for v in item.nominal_voltages) == ("0", "-5")


def test_ground_aliases_do_not_establish_a_voltage_bridge() -> None:
    source = ground_bridge_fixture(second="0V")
    source = source.model_copy(update={"nets": {"GND": ("R1.1",), "0V": ("R1.2",)}})
    assert not zero_ohm_ground_bridges(source)
