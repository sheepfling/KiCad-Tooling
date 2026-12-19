"""Review zero-ohm links between distinct voltage-labelled rails."""

import pytest

from kicad_tooling.hwrepo.component_zero_ohm_rail_bridges import zero_ohm_rail_bridges
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.test_two_pin_passive_open import passive_open_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id="component.zero_ohm_rail_bridge"),
]


def rail_bridge_fixture(value: str = "0R", second: str = "+5V") -> NetlistContract:
    source = passive_open_netlist(state="connected")
    component = source.components["R1"].model_copy(update={"value": value})
    return source.model_copy(
        update={"components": {"R1": component}, "nets": {"+3V3": ("R1.1",), second: ("R1.2",)}}
    )


def test_zero_ohm_different_rails_are_reviewed() -> None:
    (item,) = zero_ohm_rail_bridges(rail_bridge_fixture())
    assert tuple(str(v) for v in item.nominal_voltages) == ("3.3", "5")


@pytest.mark.parametrize(("value", "second"), (("10k", "+5V"), ("0R", "3.3V"), ("0R", "SIGNAL")))
def test_other_resistors_or_labels_are_quiet(value: str, second: str) -> None:
    assert not zero_ohm_rail_bridges(rail_bridge_fixture(value, second))
