"""Review series elements across distinct voltage labels."""

import pytest

from kicad_tooling.hwrepo.component_series_element_rail_bridges import series_element_rail_bridges
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.test_two_pin_passive_open import passive_open_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id="component.series_element_rail_bridge"),
]


def series_bridge_fixture(value: str = "0R", second: str = "+5V") -> NetlistContract:
    source = passive_open_netlist(state="connected")
    component = source.components["R1"].model_copy(update={"value": value})
    return source.model_copy(
        update={
            "component_symbols": {"R1": "Device:Fuse"},
            "components": {"R1": component},
            "nets": {"+3V3": ("R1.1",), second: ("R1.2",)},
        }
    )


def test_series_element_rail_bridge_is_reviewed() -> None:
    (item,) = series_element_rail_bridges(series_bridge_fixture())
    assert tuple(str(v) for v in item.nominal_voltages) == ("3.3", "5")


@pytest.mark.parametrize(("value", "second"), (("1A", "GND"), ("1A", "SIGNAL"), ("1A", "3.3V")))
def test_other_labels_are_quiet(value: str, second: str) -> None:
    assert not series_element_rail_bridges(series_bridge_fixture(value, second))


def test_negative_and_positive_rails_are_reviewed() -> None:
    source = series_bridge_fixture(second="-5V")
    (item,) = series_element_rail_bridges(source)
    assert tuple(str(v) for v in item.nominal_voltages) == ("3.3", "-5")
