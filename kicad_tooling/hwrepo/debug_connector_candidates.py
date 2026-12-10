"""Find generic connector contacts on exact native SWD/JTAG signal pairs."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from collections.abc import Set as AbstractSet
from dataclasses import dataclass, field
from types import MappingProxyType

from .casefold_mapping_lookup import casefolded_unique_index
from .connector_coverage import source_matched_connector_pin_evidence
from .connector_coverage_models import ConnectorCoverageReport, ConnectorMappedPinEvidence
from .connector_identity import connector_candidate_references, pin_function_is_generic
from .connector_pin_metadata import (
    ConnectorPinMetadataIndexes,
    connector_pin_metadata_matches_inventory,
)
from .debug_connector_models import DebugEndpointPair, DebugGenericConnectorPair
from .netlist_contract_models import ComponentContract, NetlistContract
from .netlist_pin_assignments import NetlistPinNetIndex, netlist_pin_net_index

_IC_REFERENCE = re.compile(r"^(?:U|IC)[0-9]+$", re.IGNORECASE)
_TOKEN = re.compile(r"[A-Z][A-Z0-9]*", re.IGNORECASE)
_ROLE_ALIASES: Mapping[str, frozenset[str]] = MappingProxyType(
    {
        "SWDIO": frozenset({"SWDIO"}),
        "SWCLK": frozenset({"SWCLK"}),
        "TMS": frozenset({"TMS", "JTMS"}),
        "TCK": frozenset({"TCK", "JTCK"}),
    }
)
_REQUIRED_ROLES: Mapping[str, tuple[str, str]] = MappingProxyType(
    {
        "SWD": ("SWDIO", "SWCLK"),
        "JTAG": ("TMS", "TCK"),
    }
)


@dataclass(slots=True)
class _DebugConnectorAccumulator:
    connector_reference: str
    connector_pin_count: int
    nets: tuple[str, str]
    contacts_by_net: dict[str, tuple[tuple[str, str], ...]]
    endpoint_pairs: set[DebugEndpointPair] = field(default_factory=lambda: set[DebugEndpointPair]())


def generic_debug_connector_pairs(
    observed: NetlistContract,
    reviewed_connector_references: tuple[str, ...] = (),
    connector_coverage: ConnectorCoverageReport | None = None,
) -> tuple[DebugGenericConnectorPair, ...]:
    """Review a complete connector with generic contacts on both exact debug nets.

    The endpoint roles come only from native fitted U/IC pin functions. The
    connector contact assignments are review evidence and do not prove that a
    programming header is intended or that any additional pin is required.
    """
    assignments = netlist_pin_net_index(observed)
    symbols = casefolded_unique_index(observed.component_symbols)
    references = casefolded_unique_index(
        {reference: reference for reference in observed.component_symbols}
    )
    components = casefolded_unique_index(observed.components)
    inventories = casefolded_unique_index(observed.component_pin_numbers)
    pin_metadata = ConnectorPinMetadataIndexes(observed)
    functions = pin_metadata.functions_by_pin_key
    dnp = {reference.casefold() for reference in observed.dnp_components}
    mapped = source_matched_connector_pin_evidence(observed, connector_coverage)
    mapped_by_pin = {pin.casefold(): item for pin, item in mapped.items()}
    not_applicable = {
        entry.reference.casefold()
        for entry in (() if connector_coverage is None else connector_coverage.entries)
        if entry.status == "NOT_APPLICABLE"
    }
    endpoint_pairs = _recognized_debug_endpoint_pairs(
        references=references,
        components=components,
        inventories=inventories,
        pin_metadata=pin_metadata,
        assignments=assignments,
        dnp=dnp,
    )

    connectors = connector_candidate_references(observed, reviewed_connector_references)
    matches: dict[tuple[str, tuple[str, str]], _DebugConnectorAccumulator] = {}
    for connector in connectors:
        connector_key = connector.casefold()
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
        pin_functions = tuple(
            functions.get(f"{connector_key}.{number.casefold()}") for number in numbers
        )
        if any(function is None for function in pin_functions):
            continue

        generic_by_net: dict[str, list[tuple[str, str]]] = {}
        ambiguous = False
        connector_reference = references[connector_key]
        for number, function in zip(numbers, pin_functions, strict=True):
            pin = f"{connector_reference}.{number}"
            nets = assignments.get(pin.casefold(), set())
            if len(nets) > 1:
                ambiguous = True
                break
            if len(nets) == 1 and pin_function_is_generic(function):
                net = next(iter(nets))
                generic_by_net.setdefault(net.casefold(), []).append((pin, function or ""))
        if ambiguous:
            continue

        for endpoint in endpoint_pairs:
            first_key = endpoint.first_net.casefold()
            second_key = endpoint.second_net.casefold()
            if first_key == second_key:
                continue
            first_contacts = generic_by_net.get(first_key, [])
            second_contacts = generic_by_net.get(second_key, [])
            if not first_contacts or not second_contacts:
                continue
            if _source_map_covers_pair(
                endpoint,
                first_contacts,
                second_contacts,
                mapped_by_pin,
            ):
                continue

            ordered_values = sorted(
                (endpoint.first_net, endpoint.second_net),
                key=lambda item: (item.casefold(), item),
            )
            ordered_nets = (ordered_values[0], ordered_values[1])
            folded_nets = (ordered_nets[0].casefold(), ordered_nets[1].casefold())
            key = (connector_key, folded_nets)
            item = matches.get(key)
            if item is None:
                item = _DebugConnectorAccumulator(
                    connector_reference=connector_reference,
                    connector_pin_count=len(numbers),
                    nets=ordered_nets,
                    contacts_by_net={
                        net.casefold(): tuple(sorted(values, key=lambda pair: _pin_sort(pair[0])))
                        for net, values in (
                            (endpoint.first_net, first_contacts),
                            (endpoint.second_net, second_contacts),
                        )
                    },
                )
                matches[key] = item
            item.endpoint_pairs.add(endpoint)

    results: list[DebugGenericConnectorPair] = []
    for item in matches.values():
        contacts = item.contacts_by_net
        nets = item.nets
        results.append(
            DebugGenericConnectorPair(
                connector_reference=item.connector_reference,
                connector_pin_count=item.connector_pin_count,
                nets=nets,
                connector_pins_by_net=tuple(
                    (
                        net,
                        tuple(pin for pin, _function in contacts[net.casefold()]),
                    )
                    for net in nets
                ),
                connector_functions_by_net=tuple(
                    (
                        net,
                        tuple(function for _pin, function in contacts[net.casefold()]),
                    )
                    for net in nets
                ),
                endpoint_pairs=tuple(
                    sorted(
                        item.endpoint_pairs,
                        key=lambda pair: (
                            pair.reference.casefold(),
                            pair.reference,
                            pair.mode,
                            pair.first_role,
                            pair.second_role,
                        ),
                    )
                ),
            )
        )
    return tuple(
        sorted(
            results,
            key=lambda item: (
                item.connector_reference.casefold(),
                item.connector_reference,
                tuple(net.casefold() for net in item.nets),
            ),
        )
    )


def _recognized_debug_endpoint_pairs(
    *,
    references: Mapping[str, str],
    components: Mapping[str, ComponentContract],
    inventories: Mapping[str, tuple[str, ...]],
    pin_metadata: ConnectorPinMetadataIndexes,
    assignments: NetlistPinNetIndex,
    dnp: AbstractSet[str],
) -> tuple[DebugEndpointPair, ...]:
    endpoints: list[DebugEndpointPair] = []
    for reference_key, reference in sorted(references.items()):
        if (
            not _IC_REFERENCE.fullmatch(reference)
            or reference_key in dnp
            or reference_key not in components
        ):
            continue
        numbers = inventories.get(reference_key)
        if not numbers or len({number.casefold() for number in numbers}) != len(numbers):
            continue
        if not connector_pin_metadata_matches_inventory(reference_key, numbers, pin_metadata):
            continue
        pins_by_role: dict[str, list[str]] = {}
        for number in numbers:
            pin = f"{reference}.{number}"
            function = pin_metadata.functions_by_pin_key.get(pin.casefold())
            if function is None:
                continue
            roles = _debug_roles(function)
            for role in roles:
                pins_by_role.setdefault(role, []).append(pin)
        for mode, (first_role, second_role) in _REQUIRED_ROLES.items():
            first_pins = pins_by_role.get(first_role, [])
            second_pins = pins_by_role.get(second_role, [])
            if len(first_pins) != 1 or len(second_pins) != 1:
                continue
            first_pin, second_pin = first_pins[0], second_pins[0]
            first_nets = assignments.get(first_pin.casefold(), set())
            second_nets = assignments.get(second_pin.casefold(), set())
            if len(first_nets) != 1 or len(second_nets) != 1:
                continue
            first_net, second_net = next(iter(first_nets)), next(iter(second_nets))
            if first_net.casefold() == second_net.casefold():
                continue
            endpoints.append(
                DebugEndpointPair(
                    reference=reference,
                    mode=mode,
                    first_role=first_role,
                    first_pin=first_pin,
                    first_net=first_net,
                    second_role=second_role,
                    second_pin=second_pin,
                    second_net=second_net,
                )
            )
    return tuple(endpoints)


def _debug_roles(function: str) -> tuple[str, ...]:
    tokens = {token.upper() for token in _TOKEN.findall(function)}
    return tuple(role for role, aliases in _ROLE_ALIASES.items() if tokens & aliases)


def _source_map_covers_pair(
    endpoint: DebugEndpointPair,
    first_contacts: Sequence[tuple[str, str]],
    second_contacts: Sequence[tuple[str, str]],
    mapped_by_pin: Mapping[str, ConnectorMappedPinEvidence],
) -> bool:
    return _source_map_covers_role(
        first_contacts,
        endpoint.first_net,
        endpoint.first_role,
        mapped_by_pin,
    ) and _source_map_covers_role(
        second_contacts,
        endpoint.second_net,
        endpoint.second_role,
        mapped_by_pin,
    )


def _source_map_covers_role(
    contacts: Sequence[tuple[str, str]],
    net: str,
    role: str,
    mapped_by_pin: Mapping[str, ConnectorMappedPinEvidence],
) -> bool:
    for pin, _function in contacts:
        mapped = mapped_by_pin.get(pin.casefold())
        if (
            mapped is None
            or mapped.nets != (net,)
            or not _compatible_debug_roles(role).intersection(_debug_roles(mapped.interface_signal))
        ):
            return False
    return bool(contacts)


def _compatible_debug_roles(role: str) -> frozenset[str]:
    if role in {"SWDIO", "TMS"}:
        return frozenset({"SWDIO", "TMS"})
    if role in {"SWCLK", "TCK"}:
        return frozenset({"SWCLK", "TCK"})
    return frozenset({role})


def _pin_sort(pin: str) -> tuple[str, str]:
    return (pin.casefold(), pin)
