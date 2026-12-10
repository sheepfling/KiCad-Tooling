"""Shared scan for generic connector contacts on protocol-identified two-wire pairs."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from collections.abc import Set as AbstractSet

from .casefold_mapping_lookup import casefolded_unique_index
from .connector_coverage import source_matched_connector_pin_evidence
from .connector_coverage_models import ConnectorCoverageReport, ConnectorMappedPinEvidence
from .connector_identity import connector_candidate_references, pin_function_is_generic
from .connector_pin_metadata import (
    ConnectorPinMetadataIndexes,
    connector_pin_metadata_matches_inventory,
)
from .netlist_contract_models import ComponentContract, NetlistContract
from .netlist_pin_assignments import netlist_pin_net_index
from .two_wire_generic_connector_models import (
    TwoWireEndpointPair,
    TwoWireGenericConnectorPair,
    TwoWireSignalIdentity,
)

_IC_REFERENCE = re.compile(r"^(?:U|IC)[0-9]+$", re.IGNORECASE)
SignalIdentityResolver = Callable[[str], TwoWireSignalIdentity | None]
ConnectorRoleMatcher = Callable[[str, str, str | None], bool]


def generic_two_wire_connector_pairs(
    observed: NetlistContract,
    *,
    signal_identity: SignalIdentityResolver,
    connector_role_matches: ConnectorRoleMatcher,
    reviewed_connector_references: tuple[str, ...] = (),
    connector_coverage: ConnectorCoverageReport | None = None,
) -> tuple[TwoWireGenericConnectorPair, ...]:
    """Find generic connector assignments on exact, protocol-recognized pairs.

    Protocol-specific role parsing and connector-map interpretation stay with
    their owning rule modules. This function owns only the shared inventory,
    assignment, and source-matched connector-contact scan.
    """
    assignments = netlist_pin_net_index(observed)
    symbols = casefolded_unique_index(observed.component_symbols)
    reference_spellings = casefolded_unique_index(
        {reference: reference for reference in observed.component_symbols}
    )
    components = casefolded_unique_index(observed.components)
    inventories = casefolded_unique_index(observed.component_pin_numbers)
    pin_metadata = ConnectorPinMetadataIndexes(observed)
    functions = pin_metadata.functions_by_pin_key
    dnp = {reference.casefold() for reference in observed.dnp_components}
    connectors = connector_candidate_references(observed, reviewed_connector_references)
    mapped = source_matched_connector_pin_evidence(observed, connector_coverage)
    mapped_by_pin = {pin.casefold(): evidence for pin, evidence in mapped.items()}
    not_applicable = {
        entry.reference.casefold()
        for entry in (() if connector_coverage is None else connector_coverage.entries)
        if entry.status == "NOT_APPLICABLE"
    }
    endpoints = _recognized_endpoint_pairs(
        symbols=symbols,
        reference_spellings=reference_spellings,
        components=components,
        inventories=inventories,
        pin_metadata=pin_metadata,
        assignments=assignments,
        dnp=dnp,
        signal_identity=signal_identity,
    )
    by_pair: dict[tuple[str | None, str, str], list[TwoWireEndpointPair]] = {}
    for endpoint in endpoints:
        key = (endpoint.channel, endpoint.sda_net.casefold(), endpoint.scl_net.casefold())
        by_pair.setdefault(key, []).append(endpoint)

    findings: list[TwoWireGenericConnectorPair] = []
    for connector_reference in connectors:
        connector_key = connector_reference.casefold()
        if (
            connector_key in dnp
            or connector_key in not_applicable
            or connector_key not in symbols
            or connector_key not in components
        ):
            continue
        numbers = inventories.get(connector_key)
        if not numbers or len({number.casefold() for number in numbers}) != len(numbers):
            continue
        if not connector_pin_metadata_matches_inventory(connector_key, numbers, pin_metadata):
            continue
        connector_functions = tuple(
            functions.get(f"{connector_key}.{number.casefold()}") for number in numbers
        )
        for (channel, sda_key, scl_key), bus_endpoints in sorted(
            by_pair.items(), key=lambda item: _pair_sort_key(item[0])
        ):
            sda_net = bus_endpoints[0].sda_net
            scl_net = bus_endpoints[0].scl_net
            sda_assignments: list[tuple[str, str]] = []
            scl_assignments: list[tuple[str, str]] = []
            ambiguous = False
            for number, function in zip(numbers, connector_functions, strict=True):
                pin = f"{connector_reference}.{number}"
                nets = assignments.get(pin.casefold(), set())
                if len(nets) > 1:
                    ambiguous = True
                    break
                if len(nets) != 1 or not pin_function_is_generic(function):
                    continue
                assigned_net = next(iter(nets))
                if assigned_net.casefold() == sda_key:
                    sda_assignments.append((pin, function or ""))
                elif assigned_net.casefold() == scl_key:
                    scl_assignments.append((pin, function or ""))
            if ambiguous or not sda_assignments or not scl_assignments:
                continue
            if _source_map_covers_role(
                sda_assignments, sda_net, "SDA", channel, mapped_by_pin, connector_role_matches
            ) and _source_map_covers_role(
                scl_assignments, scl_net, "SCL", channel, mapped_by_pin, connector_role_matches
            ):
                continue
            findings.append(
                TwoWireGenericConnectorPair(
                    connector_reference=connector_reference,
                    connector_pin_count=len(numbers),
                    sda_connector_pins=_ordered(item[0] for item in sda_assignments),
                    sda_connector_functions=_functions_for(sda_assignments),
                    sda_net=sda_net,
                    scl_connector_pins=_ordered(item[0] for item in scl_assignments),
                    scl_connector_functions=_functions_for(scl_assignments),
                    scl_net=scl_net,
                    endpoint_pairs=tuple(
                        sorted(
                            bus_endpoints,
                            key=lambda item: (item.reference.casefold(), item.reference),
                        )
                    ),
                )
            )
    return tuple(
        sorted(
            findings,
            key=lambda item: (
                item.connector_reference.casefold(),
                item.connector_reference,
                item.sda_net.casefold(),
                item.scl_net.casefold(),
                _pair_sort_key(
                    (
                        item.endpoint_pairs[0].channel if item.endpoint_pairs else None,
                        item.sda_net.casefold(),
                        item.scl_net.casefold(),
                    )
                ),
            ),
        )
    )


def _recognized_endpoint_pairs(
    *,
    symbols: Mapping[str, str],
    reference_spellings: Mapping[str, str],
    components: Mapping[str, ComponentContract],
    inventories: Mapping[str, tuple[str, ...]],
    pin_metadata: ConnectorPinMetadataIndexes,
    assignments: Mapping[str, AbstractSet[str]],
    dnp: AbstractSet[str],
    signal_identity: SignalIdentityResolver,
) -> tuple[TwoWireEndpointPair, ...]:
    endpoints: list[TwoWireEndpointPair] = []
    for reference_key in sorted(symbols):
        reference = reference_spellings.get(reference_key)
        if (
            reference is None
            or not _IC_REFERENCE.fullmatch(reference)
            or reference_key in dnp
            or reference_key not in components
        ):
            continue
        numbers = inventories.get(reference_key)
        if not numbers or len({number.casefold() for number in numbers}) != len(numbers):
            continue
        if not connector_pin_metadata_matches_inventory(reference_key, numbers, pin_metadata):
            continue
        roles: dict[tuple[str | None, str], list[str]] = {}
        for number in numbers:
            pin = f"{reference}.{number}"
            identity = signal_identity(
                pin_metadata.functions_by_pin_key[f"{reference_key}.{number.casefold()}"]
            )
            if identity is not None:
                roles.setdefault((identity.channel, identity.role), []).append(pin)
        channels = sorted(
            {channel for channel, _role in roles}, key=lambda item: (item is not None, item or "")
        )
        for channel in channels:
            sda_pins = roles.get((channel, "SDA"), [])
            scl_pins = roles.get((channel, "SCL"), [])
            if len(sda_pins) != 1 or len(scl_pins) != 1:
                continue
            sda_pin, scl_pin = sda_pins[0], scl_pins[0]
            sda_nets = assignments.get(sda_pin.casefold(), set())
            scl_nets = assignments.get(scl_pin.casefold(), set())
            if len(sda_nets) != 1 or len(scl_nets) != 1:
                continue
            sda_net, scl_net = next(iter(sda_nets)), next(iter(scl_nets))
            if sda_net.casefold() == scl_net.casefold():
                continue
            endpoints.append(
                TwoWireEndpointPair(
                    reference=reference,
                    channel=channel,
                    sda_pin=sda_pin,
                    sda_net=sda_net,
                    scl_pin=scl_pin,
                    scl_net=scl_net,
                )
            )
    return tuple(endpoints)


def _source_map_covers_role(
    assignments: Sequence[tuple[str, str]],
    expected_net: str,
    expected_role: str,
    expected_channel: str | None,
    mapped: Mapping[str, ConnectorMappedPinEvidence],
    connector_role_matches: ConnectorRoleMatcher,
) -> bool:
    for pin, _function in assignments:
        evidence = mapped.get(pin.casefold())
        if evidence is None:
            return False
        if not connector_role_matches(evidence.interface_signal, expected_role, expected_channel):
            return False
        if tuple(net.casefold() for net in evidence.nets) != (expected_net.casefold(),):
            return False
    return bool(assignments)


def _pair_sort_key(pair: tuple[str | None, str, str]) -> tuple[bool, str, str, str]:
    channel, sda_net, scl_net = pair
    return channel is not None, channel or "", sda_net, scl_net


def _ordered(values: Iterable[str]) -> tuple[str, ...]:
    return tuple(sorted(values, key=lambda item: (item.casefold(), item)))


def _functions_for(assignments: Iterable[tuple[str, str]]) -> tuple[str, ...]:
    by_pin = {pin.casefold(): function for pin, function in assignments}
    return tuple(by_pin[pin.casefold()] for pin in _ordered(by_pin))
