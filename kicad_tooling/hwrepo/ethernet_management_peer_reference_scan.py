"""Discover exact shared Ethernet management pairs and their reference pins."""

from __future__ import annotations

from dataclasses import dataclass

from .bus_signal_pairs import ethernet_management_function_role
from .component_references import is_integrated_circuit_reference
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import native_open_pins, netlist_pin_net_index
from .peer_reference_assignments import (
    PeerReferencePinAssignment,
    peer_reference_assignments,
)


@dataclass(frozen=True, slots=True)
class EthernetManagementPeerEndpoint:
    """One fitted IC with a unique native MDC/MDIO pair and its returns."""

    reference: str
    clock_pin: str
    clock_net: str
    data_pin: str
    data_net: str
    reference_pins: tuple[PeerReferencePinAssignment, ...]


@dataclass(frozen=True, slots=True)
class EthernetManagementPeerReferenceGroup:
    """One exact shared management bus with multiple explicit return domains."""

    clock_net: str
    data_net: str
    peers: tuple[EthernetManagementPeerEndpoint, ...]


def ethernet_management_peer_reference_groups(
    observed: NetlistContract,
) -> tuple[EthernetManagementPeerReferenceGroup, ...]:
    """Find shared MDC/MDIO groups whose known explicit references are split."""
    assignments = netlist_pin_net_index(observed)
    open_pins = native_open_pins(observed)
    inventories = {
        reference.casefold(): tuple(numbers)
        for reference, numbers in observed.component_pin_numbers.items()
    }
    symbols = {reference.casefold() for reference in observed.component_symbols}
    dnp = {reference.casefold() for reference in observed.dnp_components}
    endpoints: list[EthernetManagementPeerEndpoint] = []

    for reference in sorted(observed.components, key=lambda item: (item.casefold(), item)):
        reference_key = reference.casefold()
        pin_numbers = inventories.get(reference_key)
        if (
            not is_integrated_circuit_reference(reference)
            or reference_key in dnp
            or reference_key not in symbols
            or not pin_numbers
        ):
            continue
        known_numbers = {number.casefold() for number in pin_numbers}
        role_pins: dict[str, list[tuple[str, str, str]]] = {"clock": [], "data": []}
        for pin, function in sorted(
            observed.pin_functions.items(), key=lambda item: (item[0].casefold(), item[0])
        ):
            pin_reference, separator, number = pin.rpartition(".")
            if (
                not separator
                or pin_reference.casefold() != reference_key
                or number.casefold() not in known_numbers
                or pin.casefold() in open_pins
            ):
                continue
            role = ethernet_management_function_role(function)
            if role not in role_pins:
                continue
            nets = assignments.get(pin.casefold(), set())
            if len(nets) == 1:
                role_pins[role].append((pin, function, next(iter(nets))))
        if len(role_pins["clock"]) != 1 or len(role_pins["data"]) != 1:
            continue

        clock_pin, _clock_function, clock_net = role_pins["clock"][0]
        data_pin, _data_function, data_net = role_pins["data"][0]
        if clock_net.casefold() == data_net.casefold():
            continue
        reference_evidence = peer_reference_assignments(
            reference,
            observed,
            assignments,
            pin_numbers,
        )
        endpoints.append(
            EthernetManagementPeerEndpoint(
                reference=reference,
                clock_pin=clock_pin,
                clock_net=clock_net,
                data_pin=data_pin,
                data_net=data_net,
                reference_pins=reference_evidence.pins,
            )
        )

    grouped: dict[tuple[str, str], list[EthernetManagementPeerEndpoint]] = {}
    for endpoint in endpoints:
        key = (endpoint.clock_net.casefold(), endpoint.data_net.casefold())
        grouped.setdefault(key, []).append(endpoint)

    result: list[EthernetManagementPeerReferenceGroup] = []
    for key in sorted(grouped):
        peers = tuple(
            sorted(grouped[key], key=lambda item: (item.reference.casefold(), item.reference))
        )
        if len(peers) < 2:
            continue
        reference_domains = {pin.net.casefold() for peer in peers for pin in peer.reference_pins}
        if len(reference_domains) < 2:
            continue
        result.append(
            EthernetManagementPeerReferenceGroup(
                clock_net=peers[0].clock_net,
                data_net=peers[0].data_net,
                peers=peers,
            )
        )
    return tuple(result)
