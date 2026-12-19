"""Review capacitors across distinct voltage labels."""

import pytest

from kicad_tooling.hwrepo.component_capacitor_rail_bridges import capacitor_rail_bridges
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.test_two_pin_passive_open import passive_open_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id="component.capacitor_rail_bridge"),
]


def capacitor_bridge_fixture(value: str = "100nF", second: str = "+5V") -> NetlistContract:
    source = passive_open_netlist(state="connected")
    component = source.components["R1"].model_copy(update={"value": value})
    return source.model_copy(
        update={
            "component_symbols": {"R1": "Device:C"},
            "components": {"R1": component},
            "nets": {"+3V3": ("R1.1",), second: ("R1.2",)},
        }
    )


def test_capacitor_rail_bridge_is_reviewed() -> None:
    (item,) = capacitor_rail_bridges(capacitor_bridge_fixture())
    assert tuple(str(v) for v in item.nominal_voltages) == ("3.3", "5")


@pytest.mark.parametrize(
    ("value", "second"), (("100nF", "GND"), ("100nF", "SIGNAL"), ("100nF", "3.3V"))
)
def test_other_labels_are_quiet(value: str, second: str) -> None:
    assert not capacitor_rail_bridges(capacitor_bridge_fixture(value, second))


def test_negative_and_positive_rails_are_reviewed() -> None:
    source = capacitor_bridge_fixture(second="-5V")
    (item,) = capacitor_rail_bridges(source)
    assert tuple(str(v) for v in item.nominal_voltages) == ("3.3", "-5")
