"""Review a low-value resistor directly across a fitted fuse."""

import pytest

from kicad_tooling.hwrepo.component_fuse_low_resistance_bypass import fuse_low_resistance_bypasses
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.test_two_pin_passive_open import passive_open_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id="component.fuse_low_resistance_bypass"),
]


def bypass_fixture(*, link_net: str = "B", value: str = "1R", dnp: bool = False) -> NetlistContract:
    source = passive_open_netlist(state="connected")
    fuse = source.components["R1"]
    return source.model_copy(
        update={
            "components": {"F1": fuse, "R1": fuse.model_copy(update={"value": value})},
            "component_symbols": {"F1": "Device:Fuse", "R1": "Device:R"},
            "component_pin_numbers": {"F1": ("1", "2"), "R1": ("1", "2")},
            "complete_symbol_inventories": ("F1", "R1"),
            "pin_electrical_types": {
                "F1.1": "passive",
                "F1.2": "passive",
                "R1.1": "passive",
                "R1.2": "passive",
            },
            "nets": {"A": ("F1.1", "R1.2"), link_net: ("F1.2", "R1.1")},
            "dnp_components": ("R1",) if dnp else (),
        }
    )


def test_direct_bypass_is_reviewed() -> None:
    (item,) = fuse_low_resistance_bypasses(bypass_fixture())
    assert (item.fuse, item.link, item.nets) == ("F1", "R1", ("A", "B"))


@pytest.mark.parametrize(
    "options", ({"value": "0R"}, {"value": "10.01R"}, {"dnp": True}, {"link_net": "C"})
)
def test_separate_or_ineligible_links_are_quiet(options: dict[str, str | bool]) -> None:
    source = bypass_fixture()
    if "link_net" in options:
        source = source.model_copy(
            update={"nets": {"A": ("F1.1", "R1.2"), "B": ("F1.2",), "C": ("R1.1",)}}
        )
    elif options.get("dnp"):
        source = source.model_copy(update={"dnp_components": ("R1",)})
    else:
        component = source.components["R1"].model_copy(update={"value": options["value"]})
        source = source.model_copy(update={"components": {**source.components, "R1": component}})
    assert not fuse_low_resistance_bypasses(source)
