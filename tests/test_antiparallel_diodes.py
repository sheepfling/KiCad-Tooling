"""Review antiparallel diodes on unnamed nets."""

import pytest

from kicad_tooling.hwrepo.component_antiparallel_diodes import antiparallel_diodes
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.test_fuse_zero_ohm_bypass import bypass_fixture

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id="component.antiparallel_diodes"),
]


def antiparallel_fixture() -> NetlistContract:
    source = bypass_fixture()
    component = source.components["R1"]
    return source.model_copy(
        update={
            "components": {"D1": component, "D2": component},
            "component_symbols": {"D1": "Device:D", "D2": "Device:D"},
            "component_pin_numbers": {"D1": ("1", "2"), "D2": ("1", "2")},
            "complete_symbol_inventories": ("D1", "D2"),
            "pin_functions": {"D1.1": "A", "D1.2": "K", "D2.1": "A", "D2.2": "K"},
            "pin_electrical_types": {
                "D1.1": "passive",
                "D1.2": "passive",
                "D2.1": "passive",
                "D2.2": "passive",
            },
            "nets": {"A": ("D1.1", "D2.2"), "B": ("D1.2", "D2.1")},
        }
    )


def test_antiparallel_diodes_are_reviewed() -> None:
    (item,) = antiparallel_diodes(antiparallel_fixture())
    assert item.references == ("D1", "D2")
    assert item.anode_pins == ("D1.1", "D2.1")
    assert item.nets == ("A", "B")


@pytest.mark.parametrize("case", ("aligned", "dnp", "open", "ambiguous", "unsupported"))
def test_aligned_and_ineligible_controls_are_quiet(case: str) -> None:
    source = antiparallel_fixture()
    if case == "aligned":
        source = source.model_copy(update={"nets": {"A": ("D1.1", "D2.1"), "B": ("D1.2", "D2.2")}})
    elif case == "dnp":
        source = source.model_copy(update={"dnp_components": ("D2",)})
    elif case == "open":
        source = source.model_copy(update={"nets": {"A": ("D1.1", "D2.2"), "B": ("D1.2",)}})
    elif case == "ambiguous":
        source = source.model_copy(update={"nets": {**source.nets, "C": ("D2.1",)}})
    else:
        source = source.model_copy(
            update={"component_symbols": {"D1": "Device:Other", "D2": "Device:D"}}
        )
    assert not antiparallel_diodes(source)
