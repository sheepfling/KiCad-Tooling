"""Bind CAN peer-reference observations to policy and source coverage."""

from __future__ import annotations

from typing import Literal

from .can_peer_reference_models import (
    CanPeerReferenceBusCoverage,
    CanPeerReferenceCandidateSource,
    CanPeerReferenceCoverageReport,
    CanPeerReferenceEndpointEvidence,
    CanPeerReferencePinAssignmentEvidence,
)
from .can_peer_reference_scan import CanPeerReferenceBus, CanPeerReferenceScan
from .design_lint_rule_mode_index import DesignLintRuleModeIndex


def _candidate_source(bus: CanPeerReferenceBus) -> CanPeerReferenceCandidateSource:
    """Persist exact line, endpoint, and explicit reference-pin evidence for a candidate bus."""
    if bus.disposition == "SPLIT_REFERENCE_REVIEW":
        source_disposition: Literal["SPLIT_REFERENCE_REVIEW", "PARTIAL_SPLIT_REFERENCE_REVIEW"] = (
            "SPLIT_REFERENCE_REVIEW"
        )
    elif bus.disposition == "PARTIAL_SPLIT_REFERENCE_REVIEW":
        source_disposition = "PARTIAL_SPLIT_REFERENCE_REVIEW"
    else:
        raise ValueError("CAN candidate source requires a split-reference review bus")
    return CanPeerReferenceCandidateSource(
        canh_net=bus.canh_net,
        canl_net=bus.canl_net,
        endpoints=tuple(
            CanPeerReferenceEndpointEvidence(
                reference=item.reference,
                canh_pin=item.canh_pin,
                canh_net=item.canh_net,
                canl_pin=item.canl_pin,
                canl_net=item.canl_net,
                reference_net=item.reference_net,
                reference_pins=tuple(
                    CanPeerReferencePinAssignmentEvidence(
                        pin=pin.pin,
                        function=pin.function,
                        electrical_type=pin.electrical_type,
                        net=pin.net,
                    )
                    for pin in item.reference_pins
                ),
            )
            for item in bus.endpoints
        ),
        incomplete_references=bus.incomplete_references,
        disposition=source_disposition,
    )


def can_peer_reference_coverage(
    scan: CanPeerReferenceScan,
    rule_modes: DesignLintRuleModeIndex,
    netlist_sha256: str,
    candidate_bus_keys: frozenset[tuple[str, str]] | None = None,
) -> CanPeerReferenceCoverageReport:
    """Count shared CAN applicability and component-peer duplicate coverage."""
    rule_id: Literal["bus.can_peer_reference_review"] = "bus.can_peer_reference_review"
    mode = rule_modes.mode_for(rule_id)
    entries = tuple(
        CanPeerReferenceBusCoverage(
            canh_net=bus.canh_net,
            canl_net=bus.canl_net,
            participants=tuple(item.reference for item in bus.endpoints),
            reference_nets=tuple(
                sorted(
                    {
                        item.reference_net
                        for item in bus.endpoints
                        if item.reference_net is not None
                    },
                    key=lambda item: (item.casefold(), item),
                )
            ),
            incomplete_references=bus.incomplete_references,
            disposition=(
                "COMPONENT_PEER_REVIEW_COVERS"
                if candidate_bus_keys is not None
                and bus.disposition == "SPLIT_REFERENCE_REVIEW"
                and (bus.canh_net.casefold(), bus.canl_net.casefold()) not in candidate_bus_keys
                else bus.disposition
            ),
        )
        for bus in scan.buses
    )
    incomplete_count = sum(
        item.disposition in {"INCOMPLETE", "PARTIAL_SPLIT_REFERENCE_REVIEW"} for item in entries
    )
    split_count = sum(
        item.disposition
        in {
            "SPLIT_REFERENCE_REVIEW",
            "PARTIAL_SPLIT_REFERENCE_REVIEW",
            "COMPONENT_PEER_REVIEW_COVERS",
        }
        for item in entries
    )
    candidate_count = sum(
        item.disposition in {"SPLIT_REFERENCE_REVIEW", "PARTIAL_SPLIT_REFERENCE_REVIEW"}
        for item in entries
    )
    status: Literal["NO_SHARED_CAN_BUSES", "INCOMPLETE", "EVALUATED"] = (
        "NO_SHARED_CAN_BUSES" if not entries else "INCOMPLETE" if incomplete_count else "EVALUATED"
    )
    source_buses = tuple(
        bus
        for bus in scan.reviews
        if candidate_bus_keys is None
        or (bus.canh_net.casefold(), bus.canl_net.casefold()) in candidate_bus_keys
    )
    return CanPeerReferenceCoverageReport(
        rule_id=rule_id,
        status=status,
        mode=mode,
        netlist_sha256=netlist_sha256,
        recognized_endpoint_count=scan.recognized_endpoint_count,
        shared_can_bus_count=len(entries),
        common_reference_bus_count=sum(item.disposition == "COMMON_REFERENCE" for item in entries),
        incomplete_reference_bus_count=incomplete_count,
        split_reference_bus_count=split_count,
        candidate_group_count=candidate_count,
        component_peer_covered_bus_count=sum(
            item.disposition == "COMPONENT_PEER_REVIEW_COVERS" for item in entries
        ),
        entries=entries,
        candidate_sources=tuple(_candidate_source(bus) for bus in source_buses),
    )
