"""An open supply pin must not hide a split between other supply pins."""

import pytest

from kicad_tooling.hwrepo.component_pin_patterns import (
    component_supply_pins_on_different_nets,
    unconnected_named_component_pins,
)
from tests.design_lint_fixtures import repeated_component_supply_pins

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


@pytest.mark.parametrize("split", (False, True))
@pytest.mark.design_lint_rule(rule_id="component.repeated_supply_pin_function")
def test_open_pin_does_not_mask_assigned_supply_split(split):
    source = repeated_component_supply_pins()
    source = source.model_copy(
        update={
            "component_pin_numbers": {"U1": ("1", "2", "3")},
            "pin_functions": {"U1.1": "VDD", "U1.2": "VDD", "U1.3": "VDD"},
            "nets": {"A": ("U1.1",), "B": ("U1.2",)} if split else {"A": ("U1.1", "U1.2")},
        }
    )
    groups = component_supply_pins_on_different_nets(source)
    assert bool(groups) == split
    if split:
        assert groups[0].pins == {"U1.1": ("A",), "U1.2": ("B",)}
    assert any(item.pin == "U1.3" for item in unconnected_named_component_pins(source))


def test_dnp_named_power_pins_do_not_generate_open_findings():
    source = repeated_component_supply_pins(second_pin_assigned=False)
    source = source.model_copy(update={"dnp_components": ("u1",)})
    assert unconnected_named_component_pins(source) == ()
    assert component_supply_pins_on_different_nets(source) == ()


@pytest.mark.parametrize(
    "changes",
    [
        {"pin_electrical_types": {"U1.1": "no_connect"}},
        {"component_pin_numbers": {"U1": ("1",)}},
        {"nets": {"A": ("U1.1",), "B": ("U1.2", "U1.2")}},
    ],
)
@pytest.mark.design_lint_rule(rule_id="component.repeated_supply_pin_function")
def test_supply_split_requires_reliable_native_assignments(changes):
    source = repeated_component_supply_pins().model_copy(update=changes)
    assert component_supply_pins_on_different_nets(source) == ()


@pytest.mark.parametrize(
    "changes",
    [
        {"unconnected_nets": {"open": ("U1.1",)}},
        {"component_pin_numbers": {"U1": ("2",)}},
        {"pin_functions": {"U1.1": "VDD", "u1.1": "VDD"}},
    ],
)
def test_open_supply_requires_consistent_native_pin_evidence(changes):
    source = repeated_component_supply_pins(second_pin_assigned=False).model_copy(update=changes)
    assert not any(pin.pin.casefold() == "u1.1" for pin in unconnected_named_component_pins(source))


@pytest.mark.design_lint_rule(rule_id="component.unconnected_power_input")
def test_generic_open_requires_unambiguous_inventory_and_metadata():
    from kicad_tooling.hwrepo.component_pin_patterns import (
        unconnected_generic_power_input_component_pins,
    )
    from tests.design_lint_fixtures import generic_component_power_input_netlist

    source = generic_component_power_input_netlist()
    assert len(unconnected_generic_power_input_component_pins(source)) == 1
    for changes in (
        {"component_pin_numbers": {"U1": ("2",)}},
        {"pin_functions": {"U1.1": "1", "u1.1": "1"}},
        {"nets": {"A": ("U1.1",)}, "unconnected_nets": {"open": ("U1.1",)}},
    ):
        assert not unconnected_generic_power_input_component_pins(source.model_copy(update=changes))


@pytest.mark.design_lint_rule(rule_id="component.unconnected_power_input")
def test_generic_open_rejects_ambiguous_type_or_inventory():
    from kicad_tooling.hwrepo.component_pin_patterns import (
        unconnected_generic_power_input_component_pins,
    )
    from tests.design_lint_fixtures import generic_component_power_input_netlist

    source = generic_component_power_input_netlist()
    for changes in (
        {"pin_electrical_types": {"U1.1": "power_in", "u1.1": "power_out"}},
        {"component_pin_numbers": {"U1": ("1", "1", "2")}},
        {"component_symbols": {"U1": "Synthetic:A", "u1": "Synthetic:B"}},
    ):
        assert not unconnected_generic_power_input_component_pins(source.model_copy(update=changes))
