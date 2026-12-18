"""Identify reliable fitted native power outputs for return-label review."""

from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import (
    ambiguous_native_pin_spellings,
    native_open_pins,
    netlist_pin_inventory_contains,
    netlist_pin_net_assignments,
)


def fitted_power_outputs_by_net(observed: NetlistContract) -> dict[str, tuple[str, ...]]:
    """Group uniquely assigned, fitted power outputs by native net."""
    dnp = {reference.casefold() for reference in observed.dnp_components}
    unusable = native_open_pins(observed) | ambiguous_native_pin_spellings(observed)
    assignments = netlist_pin_net_assignments(observed)
    outputs: dict[str, list[str]] = {}
    for pin, electrical_type in observed.pin_electrical_types.items():
        if electrical_type.casefold() != "power_out" or pin.casefold() in unusable:
            continue
        reference, separator, _ = pin.rpartition(".")
        if (
            not separator
            or reference.startswith("#")
            or reference not in observed.components
            or reference.casefold() in dnp
            or netlist_pin_inventory_contains(observed, pin) is not True
        ):
            continue
        nets = assignments.get(pin.casefold(), ())
        if len(nets) == 1:
            outputs.setdefault(nets[0], []).append(pin)
    return {net: tuple(sorted(pins, key=str.casefold)) for net, pins in outputs.items()}
