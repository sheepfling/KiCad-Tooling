"""Recognize unmodeled fitted passive branches affecting mapped RC nodes."""

from __future__ import annotations

from .capacitor_symbols import is_capacitor_symbol
from .casefold_mapping_lookup import lookup_unique_casefold as _lookup
from .component_references import is_capacitor_reference
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import native_open_pins
from .rc_filter_models import RcFilterRequirement
from .resistor_inventory import unparsed_resistors_on_net
from .resistor_paths import direct_resistors


def rc_pin_nets(observed: NetlistContract, pin: str) -> tuple[str, ...]:
    if pin.casefold() in native_open_pins(observed):
        return ()
    return tuple(
        sorted(
            net
            for net, pins in observed.nets.items()
            if any(candidate.casefold() == pin.casefold() for candidate in pins)
        )
    )


def unlisted_rc_components(
    requirement: RcFilterRequirement,
    observed: NetlistContract,
) -> tuple[str, ...]:
    mapped = {requirement.resistor_reference.casefold(), requirement.capacitor_reference.casefold()}
    dnp = {reference.casefold() for reference in observed.dnp_components}
    relevant_pairs = {
        frozenset((requirement.input_net.casefold(), requirement.filtered_net.casefold())),
        frozenset((requirement.filtered_net.casefold(), requirement.reference_net.casefold())),
        frozenset((requirement.input_net.casefold(), requirement.reference_net.casefold())),
    }
    extras: set[str] = set()
    for resistor in direct_resistors(observed, include_zero_ohm=True, include_device_r_symbol=True):
        if resistor.reference.casefold() in mapped:
            continue
        pair = frozenset((resistor.first_net.casefold(), resistor.second_net.casefold()))
        if pair in relevant_pairs or requirement.filtered_net.casefold() in pair:
            extras.add(resistor.reference)

    for net in (requirement.input_net, requirement.filtered_net, requirement.reference_net):
        extras.update(
            reference
            for reference in unparsed_resistors_on_net(
                observed,
                net,
                other_nets=frozenset(
                    (requirement.input_net, requirement.filtered_net, requirement.reference_net)
                ),
            )
            if reference.casefold() not in mapped
        )

    extras.update(
        reference
        for reference in unparsed_resistors_on_net(observed, requirement.filtered_net)
        if reference.casefold() not in mapped
    )

    for reference in observed.components:
        if (
            reference.casefold() in mapped
            or reference.casefold() in dnp
            or not (
                is_capacitor_reference(reference)
                or is_capacitor_symbol(_lookup(observed.component_symbols, reference) or "")
            )
        ):
            continue
        inventory = _lookup(observed.component_pin_numbers, reference)
        if inventory is None or len(inventory) != 2:
            continue
        assignments = tuple(rc_pin_nets(observed, f"{reference}.{number}") for number in inventory)
        if any(len(nets) != 1 for nets in assignments):
            continue
        pair = frozenset(nets[0].casefold() for nets in assignments)
        if pair in relevant_pairs or (
            len(pair) == 2 and requirement.filtered_net.casefold() in pair
        ):
            extras.add(reference)
    return tuple(sorted(extras, key=str.casefold))
