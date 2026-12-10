"""Review crossed USB 2.0 data pairs between connector and PHY endpoints."""

from __future__ import annotations

from .bus_signal_pairs import usb_data_function_identity
from .connector_identity import connector_candidate_references
from .design_lint_types import Candidate
from .design_lint_usb_peer_data_crossing_candidate_evidence import (
    USB_PEER_DATA_PAIR_CROSSED_RULE_ID,
    UsbPeerDataCrossingCandidate,
    UsbPeerDataCrossingEvidence,
    usb_data_path_map_matches_peer_pair,
    usb_peer_data_crossing_shunts,
)
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract
from .usb_data_path_models import UsbDataPathMap
from .usb_peer_endpoint_analysis import (
    IC_REFERENCE,
    pin_net_index,
    usb_endpoints,
)

RULE_ID = USB_PEER_DATA_PAIR_CROSSED_RULE_ID


def usb_peer_data_pair_crossing_candidates(
    observed: NetlistContract,
    path_map: UsbDataPathMap | None = None,
    declared_connector_references: tuple[str, ...] = (),
    *,
    netlist_sha256: Digest | None = None,
) -> tuple[Candidate, ...]:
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
    )
    phys = usb_endpoints(
        phy_references,
        observed,
        assignments,
        connector=False,
    )
    findings: list[Candidate] = []

    for connector in connectors:
        for phy in phys:
            if (
                connector.signal_family != "USB 2.0 data"
                or phy.signal_family != "USB 2.0 data"
                or connector.port_group != phy.port_group
                or usb_data_path_map_matches_peer_pair(
                    path_map,
                    connector.reference,
                    phy.reference,
                    connector.port_group,
                )
                or connector.positive_net.casefold() != phy.negative_net.casefold()
                or connector.negative_net.casefold() != phy.positive_net.casefold()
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
                connector.reference_net.casefold(),
                phy.reference_net.casefold(),
            }
            positive_shunts = usb_peer_data_crossing_shunts(
                connector.positive_pins,
                phy.negative_pins,
                connector.positive_net,
                reference_nets,
                assignments.pin_keys_by_net_key,
                observed,
            )
            negative_shunts = usb_peer_data_crossing_shunts(
                connector.negative_pins,
                phy.positive_pins,
                connector.negative_net,
                reference_nets,
                assignments.pin_keys_by_net_key,
                observed,
            )
            if positive_shunts is None or negative_shunts is None:
                continue

            source_evidence = UsbPeerDataCrossingEvidence(
                observed=observed,
                netlist_sha256=netlist_sha256,
                path_map=path_map,
                declared_connector_references=declared_connector_references,
                connector=connector,
                phy=phy,
                connector_positive_shunts=positive_shunts,
                connector_negative_shunts=negative_shunts,
            )
            findings.append(UsbPeerDataCrossingCandidate.from_source_evidence(source_evidence))

    return tuple(
        sorted(
            findings,
            key=lambda item: (item.subject.casefold(), item.subject),
        )
    )
