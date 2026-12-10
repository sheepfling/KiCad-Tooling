"""Shared indexes for native netlist pin assignments."""

from __future__ import annotations

from collections.abc import Mapping
from collections.abc import Set as AbstractSet
from dataclasses import dataclass
from types import MappingProxyType
from typing import NewType, TypeAlias

from .casefold_mapping_lookup import lookup_unique_casefold
from .netlist_contract_models import NetlistContract

NetlistPinNetIndex = NewType("NetlistPinNetIndex", Mapping[str, AbstractSet[str]])
NetlistExactPinNetIndex = NewType("NetlistExactPinNetIndex", Mapping[str, AbstractSet[str]])
NetlistCasefoldedNetPinIndex = NewType(
    "NetlistCasefoldedNetPinIndex", Mapping[str, AbstractSet[str]]
)
NetlistCasefoldedNetPinKeyIndex = NewType(
    "NetlistCasefoldedNetPinKeyIndex", Mapping[str, AbstractSet[str]]
)
NetlistPinElectricalTypeIndex = NewType("NetlistPinElectricalTypeIndex", Mapping[str, str])
NetlistPinNativeElectricalTypeIndex = NewType(
    "NetlistPinNativeElectricalTypeIndex", Mapping[str, str]
)
NetlistPinFunctionIndex = NewType("NetlistPinFunctionIndex", Mapping[str, str])
NetlistPinKeySet = NewType("NetlistPinKeySet", AbstractSet[str])
NetlistObservedPinNumbersByReference = NewType(
    "NetlistObservedPinNumbersByReference", Mapping[str, AbstractSet[str]]
)
NetlistPinNetAssignmentsByPin: TypeAlias = Mapping[str, tuple[str, ...]]


@dataclass(frozen=True, slots=True)
class NetlistPinEvidenceIndex:
    """Read-only native assignments and normalized pin keys by evidence source."""

    net_assignments: NetlistPinNetIndex
    known_pin_keys: NetlistPinKeySet
    electrical_types_by_pin_key: NetlistPinElectricalTypeIndex
    function_or_net_assignment_pin_keys: NetlistPinKeySet
    observed_pin_evidence_keys: NetlistPinKeySet

    @property
    def electrical_type_pin_keys(self) -> NetlistPinKeySet:
        """Return the case-folded pins with native electrical-type records."""
        return NetlistPinKeySet(frozenset(self.electrical_types_by_pin_key))

    @property
    def all_reported_pin_keys(self) -> NetlistPinKeySet:
        """Return pins reported by inventory, functions, types, or net assignments."""
        return NetlistPinKeySet(
            frozenset(self.known_pin_keys) | frozenset(self.electrical_types_by_pin_key)
        )


@dataclass(frozen=True, slots=True)
class NetlistPinAdjacencyIndex:
    """Case-folded pin/net adjacency with exact native net values."""

    nets_by_pin_key: NetlistPinNetIndex
    pin_keys_by_net_key: NetlistCasefoldedNetPinKeyIndex

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "nets_by_pin_key",
            NetlistPinNetIndex(
                MappingProxyType(
                    {pin: frozenset(nets) for pin, nets in self.nets_by_pin_key.items()}
                )
            ),
        )
        object.__setattr__(
            self,
            "pin_keys_by_net_key",
            NetlistCasefoldedNetPinKeyIndex(
                MappingProxyType(
                    {net: frozenset(pins) for net, pins in self.pin_keys_by_net_key.items()}
                )
            ),
        )


def _freeze_pin_net_assignments(
    assignments: NetlistPinNetAssignmentsByPin,
) -> NetlistPinNetIndex:
    return NetlistPinNetIndex(
        MappingProxyType({pin: frozenset(nets) for pin, nets in assignments.items()})
    )


def netlist_pin_net_index(observed: NetlistContract) -> NetlistPinNetIndex:
    """Return a read-only case-folded index of exact pin-to-net assignments."""
    return _freeze_pin_net_assignments(netlist_pin_net_assignments(observed))


def netlist_pin_function_index(observed: NetlistContract) -> NetlistPinFunctionIndex:
    """Return native pin-function text keyed by case-folded native pin name."""
    return NetlistPinFunctionIndex(
        MappingProxyType(
            {pin.casefold(): function for pin, function in observed.pin_functions.items()}
        )
    )


def netlist_pin_electrical_type_index(observed: NetlistContract) -> NetlistPinElectricalTypeIndex:
    """Return case-folded native pin electrical types keyed by folded pin name."""
    return NetlistPinElectricalTypeIndex(
        MappingProxyType(
            {
                pin.casefold(): electrical_type.casefold()
                for pin, electrical_type in observed.pin_electrical_types.items()
            }
        )
    )


def netlist_pin_native_electrical_type_index(
    observed: NetlistContract,
) -> NetlistPinNativeElectricalTypeIndex:
    """Return exact native electrical-type text keyed by case-folded pin name."""
    return NetlistPinNativeElectricalTypeIndex(
        MappingProxyType(
            {
                pin.casefold(): electrical_type
                for pin, electrical_type in observed.pin_electrical_types.items()
            }
        )
    )


def netlist_pin_nets_sorted(
    pin_net_index: NetlistPinNetIndex,
    pin: str,
) -> tuple[str, ...]:
    """Return a pin's exact native net names in lexical order."""
    nets = pin_net_index.get(pin.casefold())
    return tuple(sorted(nets if nets is not None else ()))


def netlist_pin_nets_casefold_sorted(
    pin_net_index: NetlistPinNetIndex,
    pin: str,
) -> tuple[str, ...]:
    """Return a pin's exact native net names in case-folded order."""
    nets = pin_net_index.get(pin.casefold())
    return tuple(sorted(nets if nets is not None else (), key=str.casefold))


def netlist_exact_pin_net_index(observed: NetlistContract) -> NetlistExactPinNetIndex:
    """Return a read-only index keyed by each pin's exact native spelling."""
    by_pin: dict[str, set[str]] = {}
    for net, pins in observed.nets.items():
        for pin in pins:
            by_pin.setdefault(pin, set()).add(net)
    return NetlistExactPinNetIndex(
        MappingProxyType({pin: frozenset(nets) for pin, nets in by_pin.items()})
    )


def netlist_casefolded_net_pin_index(observed: NetlistContract) -> NetlistCasefoldedNetPinIndex:
    """Return a read-only net-to-pin index grouped by case-folded net name."""
    by_net: dict[str, set[str]] = {}
    for net, pins in observed.nets.items():
        by_net.setdefault(net.casefold(), set()).update(pins)
    return NetlistCasefoldedNetPinIndex(
        MappingProxyType({net: frozenset(pins) for net, pins in by_net.items()})
    )


def netlist_pin_adjacency_index(observed: NetlistContract) -> NetlistPinAdjacencyIndex:
    """Build both case-folded directions of native pin/net membership once."""
    nets_by_pin: dict[str, set[str]] = {}
    pin_keys_by_net: dict[str, set[str]] = {}
    for net, pins in observed.nets.items():
        net_key = net.casefold()
        for pin in pins:
            pin_key = pin.casefold()
            nets_by_pin.setdefault(pin_key, set()).add(net)
            pin_keys_by_net.setdefault(net_key, set()).add(pin_key)
    return NetlistPinAdjacencyIndex(
        nets_by_pin_key=NetlistPinNetIndex(nets_by_pin),
        pin_keys_by_net_key=NetlistCasefoldedNetPinKeyIndex(pin_keys_by_net),
    )


def netlist_pin_net_assignments(observed: NetlistContract) -> NetlistPinNetAssignmentsByPin:
    """Return each pin's native net occurrences in source iteration order."""
    by_pin: dict[str, list[str]] = {}
    for net, pins in observed.nets.items():
        for pin in pins:
            by_pin.setdefault(pin.casefold(), []).append(net)
    return MappingProxyType({pin: tuple(nets) for pin, nets in by_pin.items()})


def netlist_pin_evidence_index(observed: NetlistContract) -> NetlistPinEvidenceIndex:
    """Index assignments and pin keys from each native evidence source."""
    assignments = netlist_pin_net_assignments(observed)
    known_pin_keys = {
        f"{reference}.{number}".casefold()
        for reference, numbers in observed.component_pin_numbers.items()
        for number in numbers
    }
    pin_function_keys = {pin.casefold() for pin in observed.pin_functions}
    known_pin_keys.update(pin_function_keys)
    known_pin_keys.update(assignments)
    electrical_types_by_pin_key = netlist_pin_electrical_type_index(observed)
    function_or_net_assignment_pin_keys = pin_function_keys | set(assignments)
    observed_pin_evidence_keys = function_or_net_assignment_pin_keys | set(
        electrical_types_by_pin_key
    )
    return NetlistPinEvidenceIndex(
        net_assignments=_freeze_pin_net_assignments(assignments),
        known_pin_keys=NetlistPinKeySet(frozenset(known_pin_keys)),
        electrical_types_by_pin_key=electrical_types_by_pin_key,
        function_or_net_assignment_pin_keys=NetlistPinKeySet(
            frozenset(function_or_net_assignment_pin_keys)
        ),
        observed_pin_evidence_keys=NetlistPinKeySet(frozenset(observed_pin_evidence_keys)),
    )


def netlist_observed_pin_numbers_by_reference(
    observed: NetlistContract,
) -> NetlistObservedPinNumbersByReference:
    """Return case-folded pin numbers represented by function or netlist evidence."""
    observed_pin_numbers: dict[str, set[str]] = {}
    for pin in observed.pin_functions:
        reference, pin_number = pin.rsplit(".", 1)
        observed_pin_numbers.setdefault(reference.casefold(), set()).add(pin_number.casefold())
    for assignments in (*observed.nets.values(), *observed.unconnected_nets.values()):
        for pin in assignments:
            reference, pin_number = pin.rsplit(".", 1)
            observed_pin_numbers.setdefault(reference.casefold(), set()).add(pin_number.casefold())
    return NetlistObservedPinNumbersByReference(
        MappingProxyType(
            {reference: frozenset(numbers) for reference, numbers in observed_pin_numbers.items()}
        )
    )


def netlist_pin_inventory_contains(observed: NetlistContract, pin: str) -> bool | None:
    """Check a reference.pin against native inventory; None means inventory is absent."""
    reference, separator, number = pin.rpartition(".")
    if not separator:
        return False
    inventory = lookup_unique_casefold(observed.component_pin_numbers, reference)
    if inventory is None:
        return None
    return any(str(candidate).casefold() == number.casefold() for candidate in inventory)
