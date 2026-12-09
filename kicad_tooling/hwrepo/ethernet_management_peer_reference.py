"""Review split reference domains on an exact shared Ethernet management bus."""

from __future__ import annotations

from dataclasses import dataclass

from .bus_signal_pairs import ethernet_management_function_role
from .component_references import is_integrated_circuit_reference
from .design_lint_types import Candidate
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import netlist_pin_net_index
from .peer_reference_assignments import (
    PeerReferencePinAssignment,
    peer_reference_assignments,
)
from .peer_reference_candidate_suppression import component_peer_review_covers_references

RULE_ID = "bus.ethernet_management_peer_reference_review"


@dataclass(frozen=True, slots=True)
class _EthernetManagementEndpoint:
    reference: str
    clock_pin: str
    clock_net: str
    data_pin: str
    data_net: str
    reference_pins: tuple[PeerReferencePinAssignment, ...]


def ethernet_management_peer_reference_candidates(
    observed: NetlistContract,
    component_peer_findings: tuple[Candidate, ...] = (),
) -> tuple[Candidate, ...]:
    """Prompt when exact shared MDC/MDIO peers expose separate explicit returns.

    Only fitted U/IC components with complete native pin-number inventories and
    one unambiguous, distinct MDC/MDIO pair participate. The exact exported
    signal-net pair defines the candidate group; labels and reference names do
    not infer bus membership.
    """
    assignments = netlist_pin_net_index(observed)
    inventories = {
        reference.casefold(): tuple(numbers)
        for reference, numbers in observed.component_pin_numbers.items()
    }
    symbols = {reference.casefold() for reference in observed.component_symbols}
    dnp = {reference.casefold() for reference in observed.dnp_components}
    endpoints: list[_EthernetManagementEndpoint] = []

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
            _EthernetManagementEndpoint(
                reference=reference,
                clock_pin=clock_pin,
                clock_net=clock_net,
                data_pin=data_pin,
                data_net=data_net,
                reference_pins=reference_evidence.pins,
            )
        )

    grouped: dict[tuple[str, str], list[_EthernetManagementEndpoint]] = {}
    for endpoint in endpoints:
        key = (endpoint.clock_net.casefold(), endpoint.data_net.casefold())
        grouped.setdefault(key, []).append(endpoint)

    findings: list[Candidate] = []
    for key in sorted(grouped):
        peers = tuple(
            sorted(grouped[key], key=lambda item: (item.reference.casefold(), item.reference))
        )
        if len(peers) < 2:
            continue
        reference_domains = {pin.net.casefold() for item in peers for pin in item.reference_pins}
        if len(reference_domains) < 2:
            continue
        if component_peer_review_covers_references(
            tuple((item.reference, item.reference_pins) for item in peers),
            component_peer_findings,
        ):
            continue

        clock_net = peers[0].clock_net
        data_net = peers[0].data_net
        participants = tuple(item.reference for item in peers)
        evidence: dict[str, tuple[str, ...]] = {
            "MDC": (clock_net,),
            "MDIO": (data_net,),
            "participants": participants,
            "management_assignments": tuple(
                f"{item.reference}: {item.clock_pin} on {item.clock_net}; "
                f"{item.data_pin} on {item.data_net}"
                for item in peers
            ),
            "reference_assignments": tuple(
                f"{item.reference}: "
                + (
                    "; ".join(f"{pin.pin} on {pin.net}" for pin in item.reference_pins)
                    if item.reference_pins
                    else "no supported explicit return-pin assignment"
                )
                for item in peers
            ),
        }
        unavailable = tuple(item.reference for item in peers if not item.reference_pins)
        if unavailable:
            evidence["unavailable_reference_evidence"] = unavailable
        findings.append(
            Candidate(
                rule_id=RULE_ID,
                subject=f"MDC {clock_net} / MDIO {data_net}: {', '.join(participants)}",
                message=(
                    "Fitted Ethernet management endpoints share the same exact native MDC and "
                    "MDIO nets, while explicit return pins span separate nets. Review the "
                    "approved common, bonded, or isolated reference policy. Shared management "
                    "signals do not prove that return domains must be common, and this check "
                    "does not establish a physical return path."
                ),
                evidence=evidence,
            )
        )
    return tuple(findings)
