"""Reject unreliable native evidence in connector open-pin heuristics."""

import pytest

from kicad_tooling.hwrepo.connector_return_pins import (
    unconnected_generic_power_input_connector_pins,
    unconnected_generic_power_output_connector_pins,
    unconnected_named_connector_pins,
)
from tests.design_lint_fixtures import (
    generic_connector_power_input_netlist,
    generic_connector_power_output_netlist,
)
from tests.design_lint_fixtures.connector_power_cases import named_connector_power_pin_cases

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.evidence_lint]


@pytest.mark.parametrize("kind", ("named", "input", "output"))
@pytest.mark.parametrize("issue", ("missing_inventory", "duplicate_inventory", "contradiction"))
def test_open_pin_requires_consistent_native_inventory(kind: str, issue: str) -> None:
    if kind == "named":
        observed = named_connector_power_pin_cases()["unconnected-named-supply-fault"]
        scan = unconnected_named_connector_pins
    elif kind == "input":
        observed = generic_connector_power_input_netlist(references=("J1",))
        scan = unconnected_generic_power_input_connector_pins
    else:
        observed = generic_connector_power_output_netlist(references=("J1",))
        scan = unconnected_generic_power_output_connector_pins
    assert any(pin.pin == "J1.1" for pin in scan(observed))
    if issue == "missing_inventory":
        changed = observed.model_copy(update={"component_pin_numbers": {}})
    elif issue == "duplicate_inventory":
        changed = observed.model_copy(update={"component_pin_numbers": {"J1": ("1", "1")}})
    else:
        changed = observed.model_copy(
            update={"nets": {"CONNECTED": ("J1.1",)}, "unconnected_nets": {"OPEN": ("J1.1",)}}
        )
    assert not any(pin.pin == "J1.1" for pin in scan(changed))


@pytest.mark.parametrize("kind", ("named", "input", "output"))
def test_open_pin_rejects_ambiguous_native_function_spelling(kind: str) -> None:
    if kind == "named":
        observed = named_connector_power_pin_cases()["unconnected-named-supply-fault"]
        scan = unconnected_named_connector_pins
    elif kind == "input":
        observed = generic_connector_power_input_netlist(references=("J1",))
        scan = unconnected_generic_power_input_connector_pins
    else:
        observed = generic_connector_power_output_netlist(references=("J1",))
        scan = unconnected_generic_power_output_connector_pins
    changed = observed.model_copy(
        update={"pin_functions": {**observed.pin_functions, "j1.1": "OTHER"}}
    )
    assert not any(pin.pin.casefold() == "j1.1" for pin in scan(changed))
