"""Review opposed polarized capacitors on unnamed nets."""

import pytest

from kicad_tooling.hwrepo.component_opposed_polarized_capacitors import opposed_polarized_capacitors
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.test_fuse_zero_ohm_bypass import bypass_fixture

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id="component.opposed_polarized_capacitors"),
]


def opposed_fixture() -> NetlistContract:
    source = bypass_fixture()
    component = source.components["R1"]
    return source.model_copy(
        update={
            "components": {"C1": component, "C2": component},
            "component_symbols": {"C1": "Device:C_Polarized", "C2": "Device:C_Polarized"},
            "component_pin_numbers": {"C1": ("1", "2"), "C2": ("1", "2")},
            "complete_symbol_inventories": ("C1", "C2"),
            "pin_electrical_types": {
                "C1.1": "passive",
                "C1.2": "passive",
                "C2.1": "passive",
                "C2.2": "passive",
            },
            "nets": {"A": ("C1.1", "C2.2"), "B": ("C1.2", "C2.1")},
        }
    )


def test_opposed_capacitors_are_reviewed() -> None:
    (item,) = opposed_polarized_capacitors(opposed_fixture())
    assert item.references == ("C1", "C2")
    assert item.positive_pins == ("C1.1", "C2.1")
    assert item.nets == ("A", "B")


@pytest.mark.parametrize("case", ("aligned", "dnp", "open", "ambiguous", "unsupported"))
def test_aligned_and_ineligible_controls_are_quiet(case: str) -> None:
    source = opposed_fixture()
    if case == "aligned":
        source = source.model_copy(update={"nets": {"A": ("C1.1", "C2.1"), "B": ("C1.2", "C2.2")}})
    elif case == "dnp":
        source = source.model_copy(update={"dnp_components": ("C2",)})
    elif case == "open":
        source = source.model_copy(update={"nets": {"A": ("C1.1", "C2.2"), "B": ("C1.2",)}})
    elif case == "ambiguous":
        source = source.model_copy(update={"nets": {**source.nets, "C": ("C2.1",)}})
    else:
        source = source.model_copy(
            update={"component_symbols": {"C1": "Device:C", "C2": "Device:C_Polarized"}}
        )
    assert not opposed_polarized_capacitors(source)
