"""Recognize unassigned native shield-like pins on fitted components."""

from __future__ import annotations

from dataclasses import dataclass

from .connector_identity import connector_candidate_references, is_shield_function
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import native_open_pins


@dataclass(frozen=True, slots=True)
class UnconnectedComponentShieldPin:
    """One native pin whose shield-like function has no net assignment."""

    pin: str
    function: str
    symbol: str
    electrical_type: str


def unconnected_component_shield_pins(
    observed: NetlistContract,
    declared_connector_references: tuple[str, ...] = (),
    *,
    peer_unconnected_power_output_pins: frozenset[str] = frozenset(),
) -> tuple[UnconnectedComponentShieldPin, ...]:
    """Find open, explicitly named shield pins with complete native pin evidence.

    This only recognizes exact shield/chassis/earth/frame/FG function names.
    It prompts review and makes no claim about the required bond or isolation.
    """
    connectors = {
        reference.casefold()
        for reference in connector_candidate_references(observed, declared_connector_references)
    }
    components = {reference.casefold() for reference in observed.components}
    unpopulated = {reference.casefold() for reference in observed.dnp_components}
    symbols = {
        reference.casefold(): symbol for reference, symbol in observed.component_symbols.items()
    }
    pin_inventories = {
        reference.casefold(): {number.casefold() for number in numbers}
        for reference, numbers in observed.component_pin_numbers.items()
    }
    electrical_types = {
        pin.casefold(): value for pin, value in observed.pin_electrical_types.items()
    }
    functions = {pin.casefold(): (pin, value) for pin, value in observed.pin_functions.items()}
    assigned = {pin.casefold() for pins in observed.nets.values() for pin in pins}
    assigned.difference_update(native_open_pins(observed))
    peer_outputs = {pin.casefold() for pin in peer_unconnected_power_output_pins}
    found: list[UnconnectedComponentShieldPin] = []

    for pin_key, (pin, function) in functions.items():
        if "." not in pin:
            continue
        reference, number = pin.rsplit(".", 1)
        reference_key = reference.casefold()
        electrical_type = electrical_types.get(pin_key)
        symbol = symbols.get(reference_key)
        if (
            not is_shield_function(function)
            or reference_key not in components
            or reference_key in connectors
            or reference_key in unpopulated
            or pin_key in assigned
            or pin_key in peer_outputs
            or number.casefold() not in pin_inventories.get(reference_key, set())
            or symbol is None
            or electrical_type is None
        ):
            continue
        found.append(
            UnconnectedComponentShieldPin(
                pin=pin,
                function=function,
                symbol=symbol,
                electrical_type=electrical_type,
            )
        )
    return tuple(sorted(found, key=lambda item: (item.pin.casefold(), item.pin)))
