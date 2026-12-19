"""Shared validity index for native pin connectivity evidence."""

from .casefold_mapping_lookup import casefolded_unique_index
from .native_pin_identity import is_native_pin_reference, native_pin_key
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import (
    ambiguous_native_pin_spellings,
    native_open_pins,
    netlist_pin_net_assignments,
    netlist_pin_net_index,
)


def reliable_native_pin_assignments(
    observed: NetlistContract, *, exact_net_names: bool = False
) -> dict[str, str]:
    """Return unique, inventoried assignments for fitted or unfitted components.

    Callers decide whether population matters. Explicit no-connect pins and
    conflicting spellings, electrical types, or assignments cannot establish connectivity.
    """
    electrical_types = casefolded_unique_index(observed.pin_electrical_types)
    unusable = (
        native_open_pins(observed)
        | ambiguous_native_pin_spellings(observed)
        | {
            pin.casefold()
            for pin, kind in observed.pin_electrical_types.items()
            if pin.casefold() not in electrical_types or kind.casefold() == "no_connect"
        }
    )
    component_counts: dict[str, int] = {}
    for reference in observed.components:
        key = reference.casefold()
        component_counts[key] = component_counts.get(key, 0) + 1
    components = {key for key, count in component_counts.items() if count == 1}
    inventories: dict[str, set[str] | None] = {}
    for reference, numbers in observed.component_pin_numbers.items():
        key = reference.casefold()
        folded = {number.casefold() for number in numbers}
        inventories[key] = (
            folded if key not in inventories and len(folded) == len(numbers) else None
        )
    net_counts: dict[str, int] = {}
    for net in observed.nets:
        key = net if exact_net_names else net.casefold()
        net_counts[key] = net_counts.get(key, 0) + 1
    assignments = netlist_pin_net_assignments(observed)
    inconsistent = {
        reference
        for pin in assignments
        for reference, separator, number in (pin.rpartition("."),)
        if separator
        and reference in inventories
        and (inventories[reference] is None or number not in (inventories[reference] or set()))
    }
    result: dict[str, str] = {}
    for pin, nets in assignments.items():
        reference, separator, number = pin.rpartition(".")
        inventory = inventories.get(reference)
        if (
            pin not in unusable
            and separator
            and reference in components
            and reference not in inconsistent
            and inventory is not None
            and number in inventory
            and len(nets) == 1
            and net_counts[nets[0] if exact_net_names else nets[0].casefold()] == 1
        ):
            result[pin] = nets[0]
    return result


def unreliable_assigned_native_pins(observed: NetlistContract) -> frozenset[str]:
    """Identify assigned pins whose evidence cannot establish connectivity or an open."""
    return (
        frozenset(netlist_pin_net_index(observed))
        - reliable_native_pin_assignments(observed).keys()
    )


def exact_native_pin_assignments(observed: NetlistContract) -> dict[tuple[str, str], str]:
    """Return reliable assignments indexed by exact native pin numbers."""
    reliable = reliable_native_pin_assignments(observed, exact_net_names=True)
    inventories = casefolded_unique_index(observed.component_pin_numbers)
    result: dict[tuple[str, str], str] = {}
    for net, pins in observed.nets.items():
        for pin in pins:
            if not is_native_pin_reference(pin):
                continue
            key = native_pin_key(pin)
            if reliable.get(pin.casefold()) == net and key[1] in inventories.get(key[0], ()):
                result[key] = net
    return result
