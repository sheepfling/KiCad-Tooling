"""Recognize unassigned native shield-like pins on fitted components."""

from __future__ import annotations

from dataclasses import dataclass

from .casefold_mapping_lookup import casefolded_unique_index
from .connector_identity import connector_candidate_references, is_shield_function
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import contradictory_native_pins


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
    symbols = casefolded_unique_index(observed.component_symbols)
    inventories = casefolded_unique_index(observed.component_pin_numbers)
    electrical_types = casefolded_unique_index(observed.pin_electrical_types)
    functions = casefolded_unique_index(observed.pin_functions)
    assigned = {pin.casefold() for pins in observed.nets.values() for pin in pins}
    contradictory = contradictory_native_pins(observed)
    peer_outputs = {pin.casefold() for pin in peer_unconnected_power_output_pins}
    found: list[UnconnectedComponentShieldPin] = []

    for pin, function in observed.pin_functions.items():
        pin_key = pin.casefold()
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
            or pin_key in contradictory
            or functions.get(pin_key) != function
            or pin_key in peer_outputs
            or len({n.casefold() for n in inventories.get(reference_key, ())})
            != len(inventories.get(reference_key, ()))
            or number.casefold() not in {n.casefold() for n in inventories.get(reference_key, ())}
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
