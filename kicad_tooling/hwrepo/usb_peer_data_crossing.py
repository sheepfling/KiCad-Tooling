"""Review crossed USB 2.0 data pairs between connector and PHY endpoints."""

from __future__ import annotations

from collections.abc import Mapping
from collections.abc import Set as AbstractSet

from .bus_signal_pairs import usb_data_function_identity
from .connector_identity import connector_candidate_references
from .design_lint_usb_peer_candidate_evidence import (
    UsbPeerDataPairCrossingCandidate,
    UsbPeerDataPairCrossingFindingEvidence,
    usb_data_path_map_covers_endpoint_pair,
)
from .netlist_contract_models import NetlistContract
from .usb_data_path_models import UsbDataPathMap
from .usb_peer_endpoint_analysis import (
    IC_REFERENCE,
    pin_net_index,
    usb_endpoints,
)
from .usb_peer_path_analysis import d_designated_shunt_branches

RULE_ID = "bus.usb_peer_data_pair_crossed"


def _crossed_net_shunts(
    connector_pins: tuple[str, ...],
    phy_pins: tuple[str, ...],
    net: str,
    endpoint_reference_nets: AbstractSet[str],
    net_members: Mapping[str, AbstractSet[str]],
    observed: NetlistContract,
    *,
    exact_net_identity: bool,
) -> bool:
    endpoint_pins = {pin.casefold() for pin in (*connector_pins, *phy_pins)}
    net_key = net if exact_net_identity else net.casefold()
    members = net_members.get(net_key, set())
    if not endpoint_pins <= members:
        return False
    return (
        d_designated_shunt_branches(
            observed,
            net,
            members - endpoint_pins,
            endpoint_reference_nets,
            exact_net_identity=exact_net_identity,
        )
        is not None
    )


def usb_peer_data_pair_crossing_candidates(
    observed: NetlistContract,
    path_map: UsbDataPathMap | None = None,
    declared_connector_references: tuple[str, ...] = (),
) -> tuple[UsbPeerDataPairCrossingCandidate, ...]:
    """Find direct cross-polarity USB 2.0 connector-to-PHY assignments.

    This deliberately requires an exact two-line path, allowing only the
    bounded D-designated protection branches already recognized by the USB
    peer analyzer. Labelled polarity contradictions remain with the dedicated
    USB pin/net-name rule, and authored interface maps remain with their exact
    path-contract check.
    """
    assignments = pin_net_index(observed)
    connector_references = connector_candidate_references(
        observed,
        declared_connector_references,
    )
    connector_keys = {item.casefold() for item in connector_references}
    phy_references = tuple(
        reference
        for reference in sorted(observed.components, key=lambda item: (item.casefold(), item))
        if reference.casefold() not in connector_keys and IC_REFERENCE.fullmatch(reference)
    )
    connectors = usb_endpoints(
        connector_references,
        observed,
        assignments,
        connector=True,
        exact_net_identity=True,
    )
    phys = usb_endpoints(
        phy_references,
        observed,
        assignments,
        connector=False,
        exact_net_identity=True,
    )
    findings: list[UsbPeerDataPairCrossingCandidate] = []

    for connector in connectors:
        for phy in phys:
            if (
                connector.signal_family != "USB 2.0 data"
                or phy.signal_family != "USB 2.0 data"
                or connector.port_group != phy.port_group
                or usb_data_path_map_covers_endpoint_pair(
                    path_map,
                    connector,
                    phy,
                )
                or connector.positive_net != phy.negative_net
                or connector.negative_net != phy.positive_net
            ):
                continue

            # When a net label already states USB D+/D- polarity, the existing
            # label-mismatch lint owns the more direct diagnosis.
            if any(
                usb_data_function_identity(net) is not None
                for net in (connector.positive_net, connector.negative_net)
            ):
                continue

            reference_nets = {
                connector.reference_net,
                phy.reference_net,
            }
            if not _crossed_net_shunts(
                connector.positive_pins,
                phy.negative_pins,
                connector.positive_net,
                reference_nets,
                assignments.pin_keys_by_net_name,
                observed,
                exact_net_identity=True,
            ) or not _crossed_net_shunts(
                connector.negative_pins,
                phy.positive_pins,
                connector.negative_net,
                reference_nets,
                assignments.pin_keys_by_net_name,
                observed,
                exact_net_identity=True,
            ):
                continue

            source_evidence = UsbPeerDataPairCrossingFindingEvidence(
                observed=observed,
                connector=connector,
                phy=phy,
                path_map=path_map,
                declared_connector_references=declared_connector_references,
            )
            findings.append(
                UsbPeerDataPairCrossingCandidate.from_source_evidence(
                    source_evidence,
                    subject=f"{connector.reference} / {phy.reference}: USB 2.0 data pair is crossed",
                    message=(
                        "The connector D+ pins share a native net with PHY D− pins, and connector "
                        "D− pins share a net with PHY D+ pins. Review the endpoint pin map and "
                        "intended path. Native function names identify a candidate; this check does "
                        "not verify physical routing or device behavior."
                    ),
                )
            )

    return tuple(
        sorted(
            findings,
            key=lambda item: (item.subject.casefold(), item.subject),
        )
    )
