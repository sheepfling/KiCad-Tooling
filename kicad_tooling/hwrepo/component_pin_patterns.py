"""Unconnected and repeated component pin checks."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Literal

from .casefold_mapping_lookup import casefolded_unique_index
from .connector_identity import (
    connector_candidate_references,
    is_named_supply_function,
    is_return_function,
    pin_function_is_generic,
    power_function_key,
)
from .native_pin_evidence import reliable_native_pin_assignments
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import (
    contradictory_native_pins,
    native_open_pins,
    netlist_pin_net_index,
)

UnconnectedNamedComponentPinCategory = Literal["supply", "return"]
GenericComponentPowerElectricalType = Literal["power_in", "power_out"]


@dataclass(frozen=True, slots=True)
class UnconnectedGenericPowerInputComponentPin:
    pin: str
    symbol: str
    function: str | None
    electrical_type: Literal["power_in"]


@dataclass(frozen=True, slots=True)
class UnconnectedGenericPowerOutputComponentPin:
    pin: str
    symbol: str
    function: str | None
    electrical_type: Literal["power_out"]


@dataclass(frozen=True, slots=True)
class _UnconnectedGenericPowerComponentPin:
    pin: str
    symbol: str
    function: str | None
    electrical_type: GenericComponentPowerElectricalType


def _unconnected_generic_power_component_pins(
    observed: NetlistContract,
    declared_connector_references: tuple[str, ...],
    *,
    expected_electrical_type: GenericComponentPowerElectricalType,
) -> tuple[_UnconnectedGenericPowerComponentPin, ...]:
    """Find unassigned generic native power pins on fitted non-connectors."""
    connector_references = {
        reference.casefold()
        for reference in connector_candidate_references(observed, declared_connector_references)
    }
    symbols = casefolded_unique_index(observed.component_symbols)
    component_references = {reference.casefold() for reference in observed.components}
    unpopulated = {reference.casefold() for reference in observed.dnp_components}
    connected = {pin.casefold() for pins in observed.nets.values() for pin in pins}
    connected.difference_update(native_open_pins(observed))
    functions = casefolded_unique_index(observed.pin_functions)
    inventories = casefolded_unique_index(observed.component_pin_numbers)
    contradictory = contradictory_native_pins(observed)
    function_keys = {pin.casefold() for pin in observed.pin_functions}
    types = casefolded_unique_index(observed.pin_electrical_types)
    results: list[_UnconnectedGenericPowerComponentPin] = []
    for pin, electrical_type in observed.pin_electrical_types.items():
        pin_key = pin.casefold()
        reference = pin.rsplit(".", 1)[0]
        reference_key = reference.casefold()
        symbol = symbols.get(reference_key)
        if (
            "." not in pin
            or types.get(pin_key) != electrical_type
            or electrical_type.strip().casefold() != expected_electrical_type.casefold()
            or reference_key not in component_references
            or reference_key in connector_references
            or reference_key in unpopulated
            or pin_key in connected
            or pin_key in contradictory
            or reference_key not in inventories
            or len({n.casefold() for n in inventories.get(reference_key, ())})
            != len(inventories.get(reference_key, ()))
            or pin_key.rpartition(".")[2]
            not in {n.casefold() for n in inventories.get(reference_key, ())}
            or (pin_key in function_keys and pin_key not in functions)
            or not pin_function_is_generic(functions.get(pin_key))
            or symbol is None
        ):
            continue
        results.append(
            _UnconnectedGenericPowerComponentPin(
                pin=pin,
                symbol=symbol,
                function=functions.get(pin_key),
                electrical_type=expected_electrical_type,
            )
        )
    return tuple(sorted(results, key=lambda item: (item.pin.casefold(), item.pin)))


def unconnected_generic_power_input_component_pins(
    observed: NetlistContract,
    declared_connector_references: tuple[str, ...] = (),
) -> tuple[UnconnectedGenericPowerInputComponentPin, ...]:
    """Find unassigned generic ``power_in`` pins on fitted non-connectors."""
    return tuple(
        UnconnectedGenericPowerInputComponentPin(
            pin=item.pin,
            symbol=item.symbol,
            function=item.function,
            electrical_type="power_in",
        )
        for item in _unconnected_generic_power_component_pins(
            observed,
            declared_connector_references,
            expected_electrical_type="power_in",
        )
    )


def unconnected_generic_power_output_component_pins(
    observed: NetlistContract,
    declared_connector_references: tuple[str, ...] = (),
) -> tuple[UnconnectedGenericPowerOutputComponentPin, ...]:
    """Find unassigned generic ``power_out`` pins on fitted non-connectors."""
    return tuple(
        UnconnectedGenericPowerOutputComponentPin(
            pin=item.pin,
            symbol=item.symbol,
            function=item.function,
            electrical_type="power_out",
        )
        for item in _unconnected_generic_power_component_pins(
            observed,
            declared_connector_references,
            expected_electrical_type="power_out",
        )
    )


@dataclass(frozen=True, slots=True)
class UnconnectedNamedComponentPin:
    pin: str
    function: str
    category: UnconnectedNamedComponentPinCategory


def unconnected_named_component_pins(
    observed: NetlistContract,
    declared_references: tuple[str, ...] = (),
) -> tuple[UnconnectedNamedComponentPin, ...]:
    """Find named supply/return pins on non-connector parts with no net."""
    connected = {pin.casefold() for pins in observed.nets.values() for pin in pins}
    connected.difference_update(native_open_pins(observed))
    connector_references = {
        reference.casefold()
        for reference in connector_candidate_references(observed, declared_references)
    }
    contradictory = contradictory_native_pins(observed)
    inventories = casefolded_unique_index(observed.component_pin_numbers)
    functions = casefolded_unique_index(observed.pin_functions)
    fitted_references = {reference.casefold() for reference in observed.components} - {
        reference.casefold() for reference in observed.dnp_components
    }
    results: list[UnconnectedNamedComponentPin] = []
    for pin, function in observed.pin_functions.items():
        reference = pin.rsplit(".", 1)[0]
        if (
            reference.casefold() not in fitted_references
            or reference.casefold() in connector_references
            or pin.casefold() in connected
            or pin.casefold() in contradictory
            or functions.get(pin.casefold()) != function
            or pin.rpartition(".")[2].casefold()
            not in {n.casefold() for n in inventories.get(reference.casefold(), ())}
        ):
            continue
        category: UnconnectedNamedComponentPinCategory | None = (
            "return" if is_return_function(function) else None
        )
        if category is None and is_named_supply_function(function):
            category = "supply"
        if category is not None:
            results.append(
                UnconnectedNamedComponentPin(
                    pin=pin,
                    function=function,
                    category=category,
                )
            )
    return tuple(sorted(results, key=lambda item: (item.category, item.pin, item.function)))


@dataclass(frozen=True, slots=True)
class RepeatedComponentSupplyPins:
    reference: str
    symbol: str
    function: str
    pins: Mapping[str, tuple[str, ...]]

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "pins",
            MappingProxyType({pin: tuple(nets) for pin, nets in self.pins.items()}),
        )


def component_supply_pins_on_different_nets(
    observed: NetlistContract,
    declared_references: tuple[str, ...] = (),
) -> tuple[RepeatedComponentSupplyPins, ...]:
    """Find same-component supply pins with matching roles but distinct nets."""
    pin_nets = netlist_pin_net_index(observed)
    open_pins = native_open_pins(observed)
    reliable = reliable_native_pin_assignments(observed, exact_net_names=True)

    unpopulated = {reference.casefold() for reference in observed.dnp_components}
    connector_references = {
        reference.casefold()
        for reference in connector_candidate_references(observed, declared_references)
    }
    references = casefolded_unique_index(
        {reference: reference for reference in observed.components}
    )
    symbols = casefolded_unique_index(observed.component_symbols)
    functions = casefolded_unique_index(observed.pin_functions)
    grouped: dict[tuple[str, str], list[tuple[str, str, str, tuple[str, ...]]]] = {}
    for pin, function in observed.pin_functions.items():
        reference, separator, number = pin.rpartition(".")
        reference_key = reference.casefold()
        canonical_reference = references.get(reference_key)
        if (
            not separator
            or pin.casefold() not in functions
            or canonical_reference is None
            or reference_key not in symbols
            or reference_key in unpopulated
            or reference_key in connector_references
        ):
            continue
        supply_key = power_function_key(function)
        if supply_key is None:
            continue
        canonical_pin = f"{canonical_reference}.{number}"
        net = reliable.get(pin.casefold())
        if net is None or pin.casefold() in open_pins:
            continue
        grouped.setdefault((reference_key, supply_key), []).append(
            (
                canonical_pin,
                canonical_reference,
                function,
                (net,) if pin_nets.get(pin.casefold()) == frozenset((net,)) else (),
            )
        )

    results: list[RepeatedComponentSupplyPins] = []
    for entries in grouped.values():
        # Open pins have a more specific finding. They must not hide a split
        # between other assigned pins in the same function group.
        entries = [entry for entry in entries if entry[3]]
        if len(entries) < 2:
            continue
        if len({nets for _, _, _, nets in entries}) == 1 and all(
            len(nets) == 1 for _, _, _, nets in entries
        ):
            continue
        entries.sort()
        _, reference, function, _ = entries[0]
        symbol = symbols[reference.casefold()]
        results.append(
            RepeatedComponentSupplyPins(
                reference=reference,
                symbol=symbol,
                function=function,
                pins={pin: nets for pin, _, _, nets in entries},
            )
        )
    return tuple(sorted(results, key=lambda item: (item.reference, item.function)))
