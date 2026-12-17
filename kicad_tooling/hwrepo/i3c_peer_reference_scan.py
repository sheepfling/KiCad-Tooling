"""Find shared I3C bus peers with split explicit reference assignments."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

from .bus_signal_roles import i3c_signal_identity
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import native_open_pins
from .peer_reference_assignments import (
    PeerReferencePinAssignment as I3cReferencePinAssignment,
)
from .peer_reference_assignments import peer_reference_assignments

_IC_REFERENCE = re.compile(r"^(?:U|IC)[0-9]+$", re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class I3cPeerEndpoint:
    """One fitted IC with one unambiguous native I3C SDA/SCL pair."""

    reference: str
    channel: str | None
    sda_pin: str
    scl_pin: str
    sda_net: str
    scl_net: str
    reference_net: str | None
    reference_pins: tuple[I3cReferencePinAssignment, ...]


@dataclass(frozen=True, slots=True)
class I3cPeerReferenceReview:
    """One shared exact I3C signal pair whose explicit references are split."""

    sda_net: str
    scl_net: str
    endpoints: tuple[I3cPeerEndpoint, ...]
    incomplete_references: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class I3cPeerReferenceBus:
    """Applicability state for one exact shared I3C SDA/SCL net pair."""

    sda_net: str
    scl_net: str
    endpoints: tuple[I3cPeerEndpoint, ...]
    incomplete_references: tuple[str, ...]
    disposition: Literal[
        "COMMON_REFERENCE",
        "INCOMPLETE",
        "SPLIT_REFERENCE_REVIEW",
        "PARTIAL_SPLIT_REFERENCE_REVIEW",
    ]


@dataclass(frozen=True, slots=True)
class I3cPeerReferenceScan:
    """Recognized fitted I3C endpoints and their shared-bus reference states."""

    recognized_endpoint_count: int
    buses: tuple[I3cPeerReferenceBus, ...]

    @property
    def reviews(self) -> tuple[I3cPeerReferenceReview, ...]:
        return tuple(
            I3cPeerReferenceReview(
                sda_net=bus.sda_net,
                scl_net=bus.scl_net,
                endpoints=bus.endpoints,
                incomplete_references=bus.incomplete_references,
            )
            for bus in self.buses
            if bus.disposition in {"SPLIT_REFERENCE_REVIEW", "PARTIAL_SPLIT_REFERENCE_REVIEW"}
        )


def scan_i3c_peer_references(observed: NetlistContract) -> I3cPeerReferenceScan:
    """Group complete native I3C endpoints by exact signal nets and inspect returns.

    I3C function labels identify candidates only. The scan does not infer bus
    membership through translators, muxes, or external wiring and never
    requires separate reference domains to be joined.
    """
    pin_nets: dict[str, set[str]] = {}
    open_pins = native_open_pins(observed)
    for net, pins in observed.nets.items():
        for pin in pins:
            if pin.casefold() not in open_pins:
                pin_nets.setdefault(pin.casefold(), set()).add(net)

    functions = {pin.casefold(): value for pin, value in observed.pin_functions.items()}
    inventories = {
        reference.casefold(): tuple(numbers)
        for reference, numbers in observed.component_pin_numbers.items()
    }
    dnp = {reference.casefold() for reference in observed.dnp_components}
    endpoints: list[I3cPeerEndpoint] = []
    for reference in sorted(observed.components, key=lambda item: (item.casefold(), item)):
        reference_key = reference.casefold()
        if not _IC_REFERENCE.fullmatch(reference) or reference_key in dnp:
            continue
        known_numbers = {number.casefold() for number in inventories.get(reference_key, ())}
        roles: dict[tuple[str | None, str], list[tuple[str, tuple[str, ...]]]] = {}
        invalid_inventory = False
        for pin_key, function in functions.items():
            pin_reference, separator, number = pin_key.rpartition(".")
            if not separator or pin_reference != reference_key:
                continue
            identity = i3c_signal_identity(function)
            if identity is None:
                continue
            if not known_numbers or number not in known_numbers:
                invalid_inventory = True
                continue
            assignments = tuple(
                sorted(pin_nets.get(pin_key, ()), key=lambda item: (item.casefold(), item))
            )
            roles.setdefault((identity.channel, identity.role), []).append(
                (f"{reference}.{number}", assignments)
            )
        if invalid_inventory:
            continue
        channels = {item[0] for item in roles}
        if len(channels) != 1:
            continue
        (channel,) = channels
        sda = roles.get((channel, "SDA"), ())
        scl = roles.get((channel, "SCL"), ())
        if len(sda) != 1 or len(scl) != 1:
            continue
        sda_pin, sda_assignments = sda[0]
        scl_pin, scl_assignments = scl[0]
        if len(sda_assignments) != 1 or len(scl_assignments) != 1:
            continue
        sda_net = sda_assignments[0]
        scl_net = scl_assignments[0]
        if sda_net.casefold() == scl_net.casefold():
            continue
        reference_evidence = peer_reference_assignments(
            reference,
            observed,
            pin_nets,
            inventories.get(reference_key, ()),
        )
        endpoints.append(
            I3cPeerEndpoint(
                reference=reference,
                channel=channel,
                sda_pin=sda_pin,
                scl_pin=scl_pin,
                sda_net=sda_net,
                scl_net=scl_net,
                reference_net=reference_evidence.net,
                reference_pins=reference_evidence.pins,
            )
        )

    grouped: dict[tuple[str, str], list[I3cPeerEndpoint]] = {}
    for endpoint in endpoints:
        grouped.setdefault((endpoint.sda_net.casefold(), endpoint.scl_net.casefold()), []).append(
            endpoint
        )

    buses: list[I3cPeerReferenceBus] = []
    for endpoints_for_bus in grouped.values():
        if len(endpoints_for_bus) < 2:
            continue
        ordered = tuple(
            sorted(endpoints_for_bus, key=lambda item: (item.reference.casefold(), item.reference))
        )
        reference_nets = {
            item.reference_net.casefold() for item in ordered if item.reference_net is not None
        }
        incomplete = tuple(item.reference for item in ordered if item.reference_net is None)
        disposition: Literal[
            "COMMON_REFERENCE",
            "INCOMPLETE",
            "SPLIT_REFERENCE_REVIEW",
            "PARTIAL_SPLIT_REFERENCE_REVIEW",
        ]
        if len(reference_nets) > 1:
            disposition = (
                "PARTIAL_SPLIT_REFERENCE_REVIEW" if incomplete else "SPLIT_REFERENCE_REVIEW"
            )
        elif incomplete:
            disposition = "INCOMPLETE"
        else:
            disposition = "COMMON_REFERENCE"
        buses.append(
            I3cPeerReferenceBus(
                sda_net=ordered[0].sda_net,
                scl_net=ordered[0].scl_net,
                endpoints=ordered,
                incomplete_references=incomplete,
                disposition=disposition,
            )
        )
    return I3cPeerReferenceScan(
        recognized_endpoint_count=len(endpoints),
        buses=tuple(
            sorted(buses, key=lambda item: (item.sda_net.casefold(), item.scl_net.casefold()))
        ),
    )


def scan_i3c_peer_reference_reviews(
    observed: NetlistContract,
) -> tuple[I3cPeerReferenceReview, ...]:
    """Return shared I3C signal pairs with known split reference evidence."""
    return scan_i3c_peer_references(observed).reviews
