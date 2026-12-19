"""Connector pin return and unconnected-contact checks."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Literal, TypeAlias

from .casefold_mapping_lookup import casefolded_unique_index
from .connector_coverage_models import ConnectorMappedPinEvidenceByComponentPin
from .connector_identity import (
    connector_candidate_references,
    connector_power_function_key,
    is_named_supply_function,
    is_return_function,
    is_shield_function,
    pin_function_is_generic,
)
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import (
    ambiguous_native_pins,
    contradictory_native_pins,
    native_open_pins,
)

UnconnectedConnectorPinCategory: TypeAlias = Literal["supply", "return"]
UnconnectedConnectorPinRoleSource: TypeAlias = Literal["native_symbol", "project_interface"]
GenericConnectorPowerType: TypeAlias = Literal["power_in", "power_out"]


def _unique_pin_inventory(observed: NetlistContract) -> dict[str, frozenset[str]]:
    inventories = casefolded_unique_index(observed.component_pin_numbers)
    return {
        reference: frozenset(number.casefold() for number in numbers)
        for reference, numbers in inventories.items()
        if len({number.casefold() for number in numbers}) == len(numbers)
    }


def _inventoried_pin(pin: str, inventories: dict[str, frozenset[str]]) -> bool:
    reference, separator, number = pin.rpartition(".")
    return bool(separator and number.casefold() in inventories.get(reference.casefold(), ()))


@dataclass(frozen=True, slots=True)
class ConnectorReturnCoverage:
    reference: str
    symbol: str
    connected_pin_count: int
    pins: Mapping[str, tuple[str, ...]]

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "pins",
            MappingProxyType({pin: tuple(nets) for pin, nets in self.pins.items()}),
        )


@dataclass(frozen=True, slots=True)
class UnconnectedNamedConnectorPin:
    pin: str
    function: str
    category: UnconnectedConnectorPinCategory
    role_source: UnconnectedConnectorPinRoleSource = "native_symbol"


@dataclass(frozen=True, slots=True)
class UnconnectedGenericPowerInputConnectorPin:
    pin: str
    symbol: str
    function: str | None
    electrical_type: Literal["power_in"]


@dataclass(frozen=True, slots=True)
class UnconnectedGenericPowerOutputConnectorPin:
    pin: str
    symbol: str
    function: str | None
    electrical_type: Literal["power_out"]


@dataclass(frozen=True, slots=True)
class _UnconnectedGenericPowerConnectorPin:
    pin: str
    symbol: str
    function: str | None
    electrical_type: str


def unconnected_named_connector_pins(
    observed: NetlistContract,
    declared_references: tuple[str, ...] = (),
    reviewed_connector_pins: ConnectorMappedPinEvidenceByComponentPin | None = None,
) -> tuple[UnconnectedNamedConnectorPin, ...]:
    """Find unassigned native or project-mapped connector supply/return pins."""
    reviewed_connector_pins = reviewed_connector_pins or {}
    unpopulated = {reference.casefold() for reference in observed.dnp_components}
    connector_references = {
        reference.casefold()
        for reference in connector_candidate_references(observed, declared_references)
    }
    connected = {pin.casefold() for pins in observed.nets.values() for pin in pins}
    connected.difference_update(native_open_pins(observed))
    unreliable = contradictory_native_pins(observed) | ambiguous_native_pins(observed)
    functions = casefolded_unique_index(observed.pin_functions)
    electrical_types = casefolded_unique_index(observed.pin_electrical_types)
    complete = {reference.casefold() for reference in observed.complete_symbol_inventories}
    symbols = casefolded_unique_index(observed.component_symbols)
    inventories = _unique_pin_inventory(observed)
    results: list[UnconnectedNamedConnectorPin] = []
    for pin in sorted(set(observed.pin_functions) | set(reviewed_connector_pins)):
        function = observed.pin_functions.get(pin, "")
        reference = pin.rsplit(".", 1)[0]
        if (
            reference.casefold() not in connector_references
            or reference.casefold() not in symbols
            or reference.casefold() in unpopulated
            or pin.casefold() in connected
            or pin.casefold() in unreliable
            or not _inventoried_pin(pin, inventories)
            or (pin in observed.pin_functions and functions.get(pin.casefold()) != function)
        ):
            continue
        category: UnconnectedConnectorPinCategory | None = (
            "return" if is_return_function(function) else None
        )
        compound_passive_supply = (
            reference.casefold() in complete
            and electrical_types.get(pin.casefold(), "").casefold() == "passive"
            and connector_power_function_key(function) is not None
        )
        if category is None and (is_named_supply_function(function) or compound_passive_supply):
            category = "supply"
        role_source = "native_symbol"
        mapped = reviewed_connector_pins.get(pin)
        if mapped is not None and mapped.unconnected_reason is not None:
            continue
        if category is None and mapped is not None and pin_function_is_generic(function):
            if mapped.role == "return":
                category = "return"
            elif mapped.role == "supply":
                category = "supply"
            if category is not None:
                function = mapped.interface_signal
                role_source = "project_interface"
        if category is not None:
            results.append(
                UnconnectedNamedConnectorPin(
                    pin=pin,
                    function=function,
                    category=category,
                    role_source=role_source,
                )
            )
    return tuple(sorted(results, key=lambda item: (item.category, item.pin, item.function)))


def _unconnected_generic_power_connector_pins(
    observed: NetlistContract,
    declared_references: tuple[str, ...] = (),
    *,
    expected_electrical_type: GenericConnectorPowerType,
    excluded_pins: frozenset[str] = frozenset(),
) -> tuple[_UnconnectedGenericPowerConnectorPin, ...]:
    """Find unassigned generic connector pins with one native power type."""
    connector_references = {
        reference.casefold()
        for reference in connector_candidate_references(observed, declared_references)
    }
    symbols_by_reference = casefolded_unique_index(observed.component_symbols)
    dnp = {reference.casefold() for reference in observed.dnp_components}
    connected = {pin.casefold() for pins in observed.nets.values() for pin in pins}
    connected.difference_update(native_open_pins(observed))
    pin_functions = casefolded_unique_index(observed.pin_functions)
    types = casefolded_unique_index(observed.pin_electrical_types)
    unreliable = contradictory_native_pins(observed) | ambiguous_native_pins(observed)
    function_keys = {pin.casefold() for pin in observed.pin_functions}
    inventories = _unique_pin_inventory(observed)
    excluded = {pin.casefold() for pin in excluded_pins}
    results: list[_UnconnectedGenericPowerConnectorPin] = []
    for pin, electrical_type in observed.pin_electrical_types.items():
        pin_key = pin.casefold()
        reference = pin.rsplit(".", 1)[0]
        reference_key = reference.casefold()
        function = pin_functions.get(pin_key)
        symbol = symbols_by_reference.get(reference_key)
        if (
            electrical_type.strip().casefold() != expected_electrical_type.casefold()
            or types.get(pin_key) != electrical_type
            or pin_key in unreliable
            or not _inventoried_pin(pin, inventories)
            or (pin_key in function_keys and pin_key not in pin_functions)
            or reference_key not in connector_references
            or reference_key in dnp
            or pin_key in connected
            or pin_key in excluded
            or not pin_function_is_generic(function)
            or symbol is None
        ):
            continue
        results.append(
            _UnconnectedGenericPowerConnectorPin(
                pin=pin,
                symbol=symbol,
                function=function,
                electrical_type=expected_electrical_type,
            )
        )
    return tuple(sorted(results, key=lambda item: (item.pin.casefold(), item.pin)))


def unconnected_generic_power_input_connector_pins(
    observed: NetlistContract,
    declared_references: tuple[str, ...] = (),
    *,
    excluded_pins: frozenset[str] = frozenset(),
) -> tuple[UnconnectedGenericPowerInputConnectorPin, ...]:
    """Find unassigned generic connector pins with the native ``power_in`` type."""
    return tuple(
        UnconnectedGenericPowerInputConnectorPin(
            pin=item.pin,
            symbol=item.symbol,
            function=item.function,
            electrical_type="power_in",
        )
        for item in _unconnected_generic_power_connector_pins(
            observed,
            declared_references,
            expected_electrical_type="power_in",
            excluded_pins=excluded_pins,
        )
    )


def unconnected_generic_power_output_connector_pins(
    observed: NetlistContract,
    declared_references: tuple[str, ...] = (),
    *,
    excluded_pins: frozenset[str] = frozenset(),
) -> tuple[UnconnectedGenericPowerOutputConnectorPin, ...]:
    """Find unassigned generic connector pins with the native ``power_out`` type."""
    return tuple(
        UnconnectedGenericPowerOutputConnectorPin(
            pin=item.pin,
            symbol=item.symbol,
            function=item.function,
            electrical_type="power_out",
        )
        for item in _unconnected_generic_power_connector_pins(
            observed,
            declared_references,
            expected_electrical_type="power_out",
            excluded_pins=excluded_pins,
        )
    )


def connectors_without_connected_return(
    observed: NetlistContract,
    declared_references: tuple[str, ...] = (),
    reviewed_connector_pins: ConnectorMappedPinEvidenceByComponentPin | None = None,
) -> tuple[ConnectorReturnCoverage, ...]:
    """Flag multi-conductor connectors with no connected native or mapped return."""
    reviewed_connector_pins = reviewed_connector_pins or {}
    unpopulated = {reference.casefold() for reference in observed.dnp_components}
    connector_references = {
        reference.casefold()
        for reference in connector_candidate_references(observed, declared_references)
    }
    symbols_by_reference = {
        reference.casefold(): (reference, symbol)
        for reference, symbol in observed.component_symbols.items()
    }
    connected_signal_pins: dict[str, set[str]] = {}
    connected_returns: dict[str, set[str]] = {}
    all_return_pins: dict[str, set[str]] = {}
    pin_nets: dict[str, set[str]] = {}
    open_pins = native_open_pins(observed)

    for pin in sorted(set(observed.pin_functions) | set(reviewed_connector_pins)):
        function = observed.pin_functions.get(pin, "")
        reference = pin.rsplit(".", 1)[0]
        if reference.casefold() not in connector_references or reference.casefold() in unpopulated:
            continue
        if reference.casefold() not in symbols_by_reference:
            continue
        mapped = reviewed_connector_pins.get(pin)
        if is_return_function(function) or (
            mapped is not None and mapped.role == "return" and pin_function_is_generic(function)
        ):
            all_return_pins.setdefault(reference, set()).add(pin)

    for net, pins in observed.nets.items():
        for pin in pins:
            if pin.casefold() in open_pins:
                continue
            reference = pin.rsplit(".", 1)[0]
            if (
                reference.casefold() not in connector_references
                or reference.casefold() in unpopulated
            ):
                continue
            if reference.casefold() not in symbols_by_reference:
                continue
            pin_nets.setdefault(pin, set()).add(net)
            function = observed.pin_functions.get(pin, "")
            mapped = reviewed_connector_pins.get(pin)
            if function and is_shield_function(function):
                continue
            connected_signal_pins.setdefault(reference, set()).add(pin)
            if is_return_function(function) or (
                mapped is not None and mapped.role == "return" and pin_function_is_generic(function)
            ):
                connected_returns.setdefault(reference, set()).add(pin)

    results: list[ConnectorReturnCoverage] = []
    for reference, pins in sorted(connected_signal_pins.items()):
        if len(pins) < 3 or connected_returns.get(reference):
            continue
        evidence_pins = pins | all_return_pins.get(reference, set())
        results.append(
            ConnectorReturnCoverage(
                reference=reference,
                symbol=symbols_by_reference[reference.casefold()][1],
                connected_pin_count=len(pins),
                pins={pin: tuple(sorted(pin_nets.get(pin, ()))) for pin in sorted(evidence_pins)},
            )
        )
    return tuple(results)
