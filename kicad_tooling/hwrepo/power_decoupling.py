"""Review hints for IC supply rails without a fitted capacitor connection."""

from __future__ import annotations

from dataclasses import dataclass

from .capacitor_symbols import is_capacitor_symbol
from .casefold_mapping_lookup import lookup_unique_casefold
from .connector_identity import connector_candidate_references, power_function_key
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import (
    ambiguous_native_pin_spellings,
    assigned_pin_numbers_by_reference,
    connected_pin_net_index,
    native_open_pins,
    native_two_pin_nets,
    netlist_pin_inventory_contains,
    netlist_pin_net_assignments,
)
from .return_nets import is_return_like_net_name


@dataclass(frozen=True, slots=True)
class PowerRailCapacitorGap:
    net: str
    input_pins: tuple[str, ...]
    component_references: tuple[str, ...]


def ic_power_rails_without_fitted_capacitors(
    observed: NetlistContract,
    declared_connector_references: tuple[str, ...] = (),
    mapped_capacitor_references: tuple[str, ...] = (),
) -> tuple[PowerRailCapacitorGap, ...]:
    """Find recognized positive rails with no fitted cap on two distinct nets.

    Pin function and net-name recognition are bounded by ``power_function_key``.
    A capacitor counts only when it connects an IC rail to a distinct net with
    a recognized return-like name or pin function. This remains a review prompt;
    it does not determine datasheet need, capacitance, placement, or a physical
    return path.
    """
    dnp = {reference.casefold() for reference in observed.dnp_components}
    connector_references = {
        reference.casefold()
        for reference in connector_candidate_references(observed, declared_connector_references)
    }
    open_pins = native_open_pins(observed)
    unusable = (
        open_pins
        | ambiguous_native_pin_spellings(observed)
        | {pin for pin, nets in netlist_pin_net_assignments(observed).items() if len(nets) != 1}
        | {
            pin.casefold()
            for pin, kind in observed.pin_electrical_types.items()
            if kind.casefold() == "no_connect"
        }
    )
    pin_nets = {
        pin: nets for pin, nets in connected_pin_net_index(observed).items() if pin not in unusable
    }
    assigned_numbers = assigned_pin_numbers_by_reference(pin_nets)
    components = {reference.casefold() for reference in observed.components}

    def connected(pin: str) -> bool:
        return (
            pin.casefold() not in unusable
            and pin.rpartition(".")[0].casefold() in components
            and netlist_pin_inventory_contains(observed, pin) is True
            and len(pin_nets.get(pin.casefold(), ())) == 1
        )

    capacitor_references = {
        reference.casefold()
        for reference, symbol in observed.component_symbols.items()
        if is_capacitor_symbol(symbol) and reference.casefold() not in dnp
    }
    capacitor_references.update(
        reference.casefold()
        for reference in mapped_capacitor_references
        if reference.casefold() not in dnp
    )
    fitted_capacitor_nets: set[str] = set()
    for reference in capacitor_references:
        if lookup_unique_casefold(observed.components, reference) is None:
            continue
        endpoints = native_two_pin_nets(observed, reference, pin_nets, assigned_numbers)
        if endpoints is None:
            continue
        assigned_nets = set(endpoints)
        return_nets = {
            net
            for net in assigned_nets
            if is_return_like_net_name(net)
            or any(
                is_return_like_net_name(observed.pin_functions.get(pin, ""))
                for pin in observed.nets.get(net, ())
                if connected(pin) and pin.rpartition(".")[0].casefold() not in dnp
            )
        }
        if return_nets and len(assigned_nets) >= 2:
            fitted_capacitor_nets.update(assigned_nets - return_nets)

    input_pins_by_net: dict[str, set[str]] = {}
    for pin, electrical_type in observed.pin_electrical_types.items():
        if electrical_type.casefold() != "power_in" or not connected(pin):
            continue
        reference = pin.rsplit(".", 1)[0]
        if (
            reference.startswith("#")
            or reference.casefold() in dnp
            or reference.casefold() in connector_references
        ):
            continue
        assigned_nets = pin_nets.get(pin.casefold(), set())
        if len(assigned_nets) != 1:
            continue
        net = next(iter(assigned_nets))
        net_pins = observed.nets.get(net, ())
        recognized_positive_rail = power_function_key(net) is not None or any(
            power_function_key(observed.pin_functions.get(net_pin, "")) is not None
            for net_pin in net_pins
            if connected(net_pin) and net_pin.rpartition(".")[0].casefold() not in dnp
        )
        if recognized_positive_rail:
            input_pins_by_net.setdefault(net, set()).add(pin)

    return tuple(
        PowerRailCapacitorGap(
            net=net,
            input_pins=tuple(sorted(pins)),
            component_references=tuple(sorted({pin.rsplit(".", 1)[0] for pin in pins})),
        )
        for net, pins in sorted(input_pins_by_net.items())
        if net not in fitted_capacitor_nets
    )
