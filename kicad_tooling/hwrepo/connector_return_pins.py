"""Connector pin return and unconnected-contact checks."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Literal, TypeAlias

from .connector_coverage_models import ConnectorMappedPinEvidenceByComponentPin
from .connector_identity import (
    connector_candidate_references,
    is_named_supply_function,
    is_return_function,
    is_shield_function,
    pin_function_is_generic,
)
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import netlist_exact_pin_net_index

UnconnectedConnectorPinCategory: TypeAlias = Literal["supply", "return"]
UnconnectedConnectorPinRoleSource: TypeAlias = Literal["native_symbol", "project_interface"]
GenericConnectorPowerType: TypeAlias = Literal["power_in", "power_out"]
GenericConnectorSignalType: TypeAlias = Literal[
    "input",
    "output",
    "bidirectional",
    "tri_state",
    "open_collector",
    "open_emitter",
]
_GENERIC_DIRECTIONAL_SIGNAL_TYPES = frozenset(
    {"input", "output", "bidirectional", "tri_state", "open_collector", "open_emitter"}
)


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
class UnconnectedGenericDirectionalSignalConnectorPin:
    pin: str
    symbol: str
    function: str | None
    electrical_type: GenericConnectorSignalType


@dataclass(frozen=True, slots=True)
class UnconnectedGenericPassiveConnectorPin:
    pin: str
    symbol: str
    function: str | None
    electrical_type: Literal["passive"] = "passive"


@dataclass(frozen=True, slots=True)
class _UnconnectedGenericConnectorPin:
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
    connected = {pin for pins in observed.nets.values() for pin in pins}
    results: list[UnconnectedNamedConnectorPin] = []
    for pin in sorted(set(observed.pin_functions) | set(reviewed_connector_pins)):
        function = observed.pin_functions.get(pin, "")
        reference = pin.rsplit(".", 1)[0]
        if (
            reference.casefold() not in connector_references
            or reference not in observed.component_symbols
            or reference.casefold() in unpopulated
            or pin in connected
        ):
            continue
        category: UnconnectedConnectorPinCategory | None = (
            "return" if is_return_function(function) else None
        )
        if category is None and is_named_supply_function(function):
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


def _unconnected_generic_connector_pins(
    observed: NetlistContract,
    declared_references: tuple[str, ...] = (),
    *,
    expected_electrical_types: frozenset[str],
    excluded_pins: frozenset[str] = frozenset(),
) -> tuple[_UnconnectedGenericConnectorPin, ...]:
    """Find unassigned generic connector pins within an explicit electrical-type set."""
    connector_references = {
        reference.casefold()
        for reference in connector_candidate_references(observed, declared_references)
    }
    symbols_by_reference = {
        reference.casefold(): (reference, symbol)
        for reference, symbol in observed.component_symbols.items()
    }
    dnp = {reference.casefold() for reference in observed.dnp_components}
    connected = {pin.casefold() for pins in observed.nets.values() for pin in pins}
    pin_functions = {pin.casefold(): function for pin, function in observed.pin_functions.items()}
    excluded = {pin.casefold() for pin in excluded_pins}
    results: list[_UnconnectedGenericConnectorPin] = []
    for pin, electrical_type in observed.pin_electrical_types.items():
        pin_key = pin.casefold()
        reference = pin.rsplit(".", 1)[0]
        reference_key = reference.casefold()
        function = pin_functions.get(pin_key)
        symbol = symbols_by_reference.get(reference_key)
        normalized_electrical_type = electrical_type.strip().casefold()
        if (
            normalized_electrical_type not in expected_electrical_types
            or reference_key not in connector_references
            or reference_key in dnp
            or pin_key in connected
            or pin_key in excluded
            or not pin_function_is_generic(function)
            or symbol is None
        ):
            continue
        results.append(
            _UnconnectedGenericConnectorPin(
                pin=pin,
                symbol=symbol[1],
                function=function,
                electrical_type=normalized_electrical_type,
            )
        )
    return tuple(sorted(results, key=lambda item: (item.pin.casefold(), item.pin)))


def _unconnected_generic_power_connector_pins(
    observed: NetlistContract,
    declared_references: tuple[str, ...] = (),
    *,
    expected_electrical_type: GenericConnectorPowerType,
    excluded_pins: frozenset[str] = frozenset(),
) -> tuple[_UnconnectedGenericConnectorPin, ...]:
    """Find unassigned generic connector pins with one native power type."""
    return _unconnected_generic_connector_pins(
        observed,
        declared_references,
        expected_electrical_types=frozenset({expected_electrical_type}),
        excluded_pins=excluded_pins,
    )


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


def unconnected_generic_directional_signal_connector_pins(
    observed: NetlistContract,
    declared_references: tuple[str, ...] = (),
    *,
    excluded_pins: frozenset[str] = frozenset(),
) -> tuple[UnconnectedGenericDirectionalSignalConnectorPin, ...]:
    """Find open generic connector pins with a directional native signal type."""
    return tuple(
        UnconnectedGenericDirectionalSignalConnectorPin(
            pin=item.pin,
            symbol=item.symbol,
            function=item.function,
            electrical_type=item.electrical_type,  # type: ignore[arg-type]
        )
        for item in _unconnected_generic_connector_pins(
            observed,
            declared_references,
            expected_electrical_types=_GENERIC_DIRECTIONAL_SIGNAL_TYPES,
            excluded_pins=excluded_pins,
        )
    )


def unconnected_generic_passive_connector_pins(
    observed: NetlistContract,
    declared_references: tuple[str, ...] = (),
    *,
    excluded_pins: frozenset[str] = frozenset(),
) -> tuple[UnconnectedGenericPassiveConnectorPin, ...]:
    """Find unassigned generic connector pins with the native passive type."""
    return tuple(
        UnconnectedGenericPassiveConnectorPin(
            pin=item.pin,
            symbol=item.symbol,
            function=item.function,
        )
        for item in _unconnected_generic_connector_pins(
            observed,
            declared_references,
            expected_electrical_types=frozenset({"passive"}),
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
    pin_nets_by_pin = netlist_exact_pin_net_index(observed)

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

    for pin in pin_nets_by_pin:
        reference = pin.rsplit(".", 1)[0]
        if reference.casefold() not in connector_references or reference.casefold() in unpopulated:
            continue
        if reference.casefold() not in symbols_by_reference:
            continue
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
                pins={
                    pin: tuple(sorted(pin_nets_by_pin.get(pin, ())))
                    for pin in sorted(evidence_pins)
                },
            )
        )
    return tuple(results)
