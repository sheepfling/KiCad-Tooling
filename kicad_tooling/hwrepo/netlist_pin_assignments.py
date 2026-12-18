"""Shared indexes for native netlist pin assignments."""

from __future__ import annotations

from collections.abc import Mapping
from collections.abc import Set as AbstractSet
from itertools import chain
from types import MappingProxyType
from typing import TypeAlias

from .casefold_mapping_lookup import lookup_unique_casefold
from .netlist_contract_models import NetlistContract

NetlistPinNetIndex: TypeAlias = Mapping[str, AbstractSet[str]]
NetlistPinNetAssignmentsByPin: TypeAlias = Mapping[str, tuple[str, ...]]
AssignedPinNumbersByReference: TypeAlias = Mapping[str, AbstractSet[str]]


def netlist_pin_net_index(observed: NetlistContract) -> NetlistPinNetIndex:
    """Return a read-only case-folded index of exact pin-to-net assignments."""
    return MappingProxyType(
        {pin: frozenset(nets) for pin, nets in netlist_pin_net_assignments(observed).items()}
    )


def netlist_pin_net_assignments(observed: NetlistContract) -> NetlistPinNetAssignmentsByPin:
    """Return each pin's native net occurrences in source iteration order."""
    by_pin: dict[str, list[str]] = {}
    for net, pins in observed.nets.items():
        for pin in pins:
            by_pin.setdefault(pin.casefold(), []).append(net)
    return MappingProxyType({pin: tuple(nets) for pin, nets in by_pin.items()})


def native_open_pins(observed: NetlistContract) -> frozenset[str]:
    """Return pins explicitly reported unconnected by the native export."""
    return frozenset(pin.casefold() for pins in observed.unconnected_nets.values() for pin in pins)


def observed_pin_numbers_by_reference(observed: NetlistContract) -> AssignedPinNumbersByReference:
    """Collect pin numbers mentioned by any native assignment or metadata record."""
    pins = chain(
        observed.pin_functions,
        observed.pin_electrical_types,
        chain.from_iterable(observed.nets.values()),
        chain.from_iterable(observed.unconnected_nets.values()),
    )
    grouped: dict[str, set[str]] = {}
    for pin in pins:
        reference, separator, number = pin.rpartition(".")
        if separator and reference and number:
            grouped.setdefault(reference.casefold(), set()).add(number.casefold())
    return MappingProxyType(
        {reference: frozenset(numbers) for reference, numbers in grouped.items()}
    )


def connected_pin_net_index(observed: NetlistContract) -> NetlistPinNetIndex:
    """Index assignments excluding pins explicitly reported open by native evidence."""
    open_pins = native_open_pins(observed)
    return MappingProxyType(
        {pin: nets for pin, nets in netlist_pin_net_index(observed).items() if pin not in open_pins}
    )


def assigned_pin_numbers_by_reference(
    nets_by_pin: NetlistPinNetIndex,
) -> AssignedPinNumbersByReference:
    """Group assigned pin numbers by reference for bounded inventory checks."""
    grouped: dict[str, set[str]] = {}
    for pin in nets_by_pin:
        reference, separator, number = pin.rpartition(".")
        if separator:
            grouped.setdefault(reference, set()).add(number)
    return MappingProxyType(
        {reference: frozenset(numbers) for reference, numbers in grouped.items()}
    )


def native_two_pin_nets(
    observed: NetlistContract,
    reference: str,
    nets_by_pin: NetlistPinNetIndex,
    assigned_numbers: AssignedPinNumbersByReference,
    *,
    reliable: Mapping[str, str] | None = None,
) -> tuple[str, str] | None:
    """Return distinct, unambiguous net assignments for a native two-pin inventory.

    Callers supply a connected index to exclude explicitly open pins.
    """
    numbers = lookup_unique_casefold(observed.component_pin_numbers, reference)
    if numbers is None or len(numbers) != 2 or len({n.casefold() for n in numbers}) != 2:
        return None
    if lookup_unique_casefold(observed.components, reference) is None:
        return None
    if assigned_numbers.get(reference.casefold(), frozenset()) != {n.casefold() for n in numbers}:
        return None
    pins = tuple(f"{reference}.{number}".casefold() for number in numbers)
    if reliable is None:
        from .native_pin_evidence import reliable_native_pin_assignments

        reliable = reliable_native_pin_assignments(observed)
    if any(reliable.get(pin) not in nets_by_pin.get(pin, ()) for pin in pins):
        return None
    assigned = [nets_by_pin.get(pin, frozenset()) for pin in pins]
    if any(len(nets) != 1 for nets in assigned):
        return None
    first, second = (next(iter(nets)) for nets in assigned)
    return (first, second) if first != second else None


def contradictory_native_pins(observed: NetlistContract) -> frozenset[str]:
    """Return pins reported both assigned and explicitly unconnected."""
    return frozenset(netlist_pin_net_index(observed)) & native_open_pins(observed)


def ambiguous_native_pins(observed: NetlistContract) -> frozenset[str]:
    """Return pins assigned to more than one distinct native net."""
    return frozenset(pin for pin, nets in netlist_pin_net_index(observed).items() if len(nets) > 1)


def netlist_pin_inventory_contains(observed: NetlistContract, pin: str) -> bool | None:
    """Check a reference.pin against native inventory; None means inventory is absent."""
    reference, separator, number = pin.rpartition(".")
    if not separator:
        return False
    inventory = lookup_unique_casefold(observed.component_pin_numbers, reference)
    if inventory is None:
        return None
    if len({number.casefold() for number in inventory}) != len(inventory):
        return None
    return any(str(candidate).casefold() == number.casefold() for candidate in inventory)


def ambiguous_native_pin_spellings(observed: NetlistContract) -> frozenset[str]:
    """Return folded pin keys with conflicting native spellings across evidence maps."""
    spellings: dict[str, set[str]] = {}
    for mapping in (
        observed.pin_functions,
        observed.pin_electrical_types,
        (pin for pins in observed.nets.values() for pin in pins),
        (pin for pins in observed.unconnected_nets.values() for pin in pins),
    ):
        for pin in mapping:
            spellings.setdefault(pin.casefold(), set()).add(pin)
    return frozenset(pin for pin, names in spellings.items() if len(names) > 1)
