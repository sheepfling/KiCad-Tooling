"""Find generic connector contacts assigned to exact Ethernet data pairs."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from collections.abc import Set as AbstractSet

from .bus_signal_pairs import ethernet_data_pair_function_role
from .casefold_mapping_lookup import casefolded_unique_index
from .connector_coverage import source_matched_connector_pin_evidence
from .connector_coverage_models import ConnectorCoverageReport, ConnectorMappedPinEvidence
from .connector_identity import connector_candidate_references, pin_function_is_generic
from .connector_pin_metadata import (
    ConnectorPinMetadataIndexes,
    connector_pin_metadata_matches_inventory,
)
from .ethernet_generic_connector_models import (
    EthernetGenericConnectorPair,
    EthernetGenericEndpointPair,
)
from .netlist_contract_models import ComponentContract, NetlistContract
from .netlist_pin_assignments import netlist_pin_net_index

_IC_REFERENCE = re.compile(r"^(?:U|IC)[0-9]+$", re.IGNORECASE)
_PAIR_ROLES = ("TX", "RX")


def generic_ethernet_connector_pairs(
    observed: NetlistContract,
    reviewed_connector_references: tuple[str, ...] = (),
    connector_coverage: ConnectorCoverageReport | None = None,
) -> tuple[EthernetGenericConnectorPair, ...]:
    """Identify generic connector contacts on both sides of an exact PHY pair.

    Native pin functions establish the Ethernet TX/RX endpoint pair. Generic
    connector functions only establish a reason to review its pinout; this
    predicate does not infer connector identity or intended wiring.
    """
    assignments = netlist_pin_net_index(observed)
    symbols = casefolded_unique_index(observed.component_symbols)
    references = casefolded_unique_index({item: item for item in observed.component_symbols})
    components = casefolded_unique_index(observed.components)
    inventories = casefolded_unique_index(observed.component_pin_numbers)
    pin_metadata = ConnectorPinMetadataIndexes(observed)
    functions = pin_metadata.functions_by_pin_key
    dnp = {reference.casefold() for reference in observed.dnp_components}
    connectors = connector_candidate_references(observed, reviewed_connector_references)
    mapped = source_matched_connector_pin_evidence(observed, connector_coverage)
    mapped_by_pin = {pin.casefold(): evidence for pin, evidence in mapped.items()}
    not_applicable = {
        item.reference.casefold()
        for item in (() if connector_coverage is None else connector_coverage.entries)
        if item.status == "NOT_APPLICABLE"
    }

    endpoints = _recognized_ethernet_endpoint_pairs(
        symbols=symbols,
        references=references,
        components=components,
        inventories=inventories,
        pin_metadata=pin_metadata,
        assignments=assignments,
        dnp=dnp,
    )
    by_pair: dict[tuple[str, str, str], list[EthernetGenericEndpointPair]] = {}
    for endpoint in endpoints:
        key = (
            endpoint.pair_role,
            endpoint.positive_net.casefold(),
            endpoint.negative_net.casefold(),
        )
        by_pair.setdefault(key, []).append(endpoint)

    findings: list[EthernetGenericConnectorPair] = []
    for reference in connectors:
        reference_key = reference.casefold()
        if (
            reference_key in dnp
            or reference_key in not_applicable
            or reference_key not in symbols
            or reference_key not in components
        ):
            continue
        numbers = inventories.get(reference_key)
        if not numbers or len({number.casefold() for number in numbers}) != len(numbers):
            continue
        if not connector_pin_metadata_matches_inventory(reference_key, numbers, pin_metadata):
            continue
        connector_functions = tuple(
            functions.get(f"{reference_key}.{number.casefold()}") for number in numbers
        )
        if any(function is None for function in connector_functions):
            continue

        for (pair_role, positive_key, negative_key), pair_endpoints in sorted(by_pair.items()):
            positive_net = pair_endpoints[0].positive_net
            negative_net = pair_endpoints[0].negative_net
            positive_pins: list[tuple[str, str]] = []
            negative_pins: list[tuple[str, str]] = []
            ambiguous = False
            for number, function in zip(numbers, connector_functions, strict=True):
                pin = f"{reference}.{number}"
                nets = assignments.get(pin.casefold(), set())
                if len(nets) > 1:
                    ambiguous = True
                    break
                if len(nets) != 1 or not pin_function_is_generic(function):
                    continue
                assigned_net = next(iter(nets)).casefold()
                if assigned_net == positive_key:
                    positive_pins.append((pin, function or ""))
                elif assigned_net == negative_key:
                    negative_pins.append((pin, function or ""))
            if ambiguous or not positive_pins or not negative_pins:
                continue
            if _source_map_covers_side(
                positive_pins, positive_net, (pair_role, "positive"), mapped_by_pin
            ) and _source_map_covers_side(
                negative_pins, negative_net, (pair_role, "negative"), mapped_by_pin
            ):
                continue
            findings.append(
                EthernetGenericConnectorPair(
                    connector_reference=reference,
                    connector_pin_count=len(numbers),
                    pair_role=pair_role,
                    positive_connector_pins=_ordered(item[0] for item in positive_pins),
                    positive_connector_functions=_functions_for(positive_pins),
                    positive_net=positive_net,
                    negative_connector_pins=_ordered(item[0] for item in negative_pins),
                    negative_connector_functions=_functions_for(negative_pins),
                    negative_net=negative_net,
                    endpoint_pairs=tuple(
                        sorted(
                            pair_endpoints,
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
                item.pair_role,
                item.positive_net.casefold(),
                item.negative_net.casefold(),
            ),
        )
    )


def _recognized_ethernet_endpoint_pairs(
    *,
    symbols: Mapping[str, str],
    references: Mapping[str, str],
    components: Mapping[str, ComponentContract],
    inventories: Mapping[str, tuple[str, ...]],
    pin_metadata: ConnectorPinMetadataIndexes,
    assignments: Mapping[str, AbstractSet[str]],
    dnp: AbstractSet[str],
) -> tuple[EthernetGenericEndpointPair, ...]:
    endpoints: list[EthernetGenericEndpointPair] = []
    for reference_key in sorted(symbols):
        reference = references.get(reference_key)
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
        by_role: dict[tuple[str, str], list[str]] = {}
        for number in numbers:
            pin = f"{reference}.{number}"
            role = ethernet_data_pair_function_role(
                pin_metadata.functions_by_pin_key[pin.casefold()]
            )
            if role is not None:
                by_role.setdefault(role, []).append(pin)
        for pair_role in _PAIR_ROLES:
            positive_pins = by_role.get((pair_role, "positive"), ())
            negative_pins = by_role.get((pair_role, "negative"), ())
            if len(positive_pins) != 1 or len(negative_pins) != 1:
                continue
            positive_pin, negative_pin = positive_pins[0], negative_pins[0]
            positive_nets = assignments.get(positive_pin.casefold(), ())
            negative_nets = assignments.get(negative_pin.casefold(), ())
            if len(positive_nets) != 1 or len(negative_nets) != 1:
                continue
            positive_net, negative_net = next(iter(positive_nets)), next(iter(negative_nets))
            if positive_net.casefold() == negative_net.casefold():
                continue
            endpoints.append(
                EthernetGenericEndpointPair(
                    reference=reference,
                    pair_role=pair_role,
                    positive_pin=positive_pin,
                    positive_net=positive_net,
                    negative_pin=negative_pin,
                    negative_net=negative_net,
                )
            )
    return tuple(endpoints)


def _source_map_covers_side(
    assignments: Sequence[tuple[str, str]],
    expected_net: str,
    expected_role: tuple[str, str],
    mapped: Mapping[str, ConnectorMappedPinEvidence],
) -> bool:
    for pin, _function in assignments:
        evidence = mapped.get(pin.casefold())
        if evidence is None or tuple(net.casefold() for net in evidence.nets) != (
            expected_net.casefold(),
        ):
            return False
        if ethernet_data_pair_function_role(evidence.interface_signal) != expected_role:
            return False
    return bool(assignments)


def _ordered(values: Iterable[str]) -> tuple[str, ...]:
    return tuple(sorted(values, key=lambda item: (item.casefold(), item)))


def _functions_for(assignments: Iterable[tuple[str, str]]) -> tuple[str, ...]:
    by_pin = {pin.casefold(): function for pin, function in assignments}
    return tuple(by_pin[pin.casefold()] for pin in _ordered(by_pin))
