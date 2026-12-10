"""Bind SPI shared-clock reference observations to lint policy and findings."""

from __future__ import annotations

from typing import Literal

from .design_lint_rule_mode_index import DesignLintRuleModeIndex
from .spi_peer_reference_models import (
    SpiClockPeerCoverage,
    SpiPeerReferenceCandidateSource,
    SpiPeerReferenceCoverageReport,
    SpiPeerReferenceEndpointEvidence,
    SpiPeerReferencePinEvidence,
)
from .spi_peer_reference_scan import SpiClockPeerBus, SpiPeerReferenceScan


def spi_peer_reference_coverage(
    scan: SpiPeerReferenceScan,
    rule_modes: DesignLintRuleModeIndex,
    netlist_sha256: str,
    candidate_clock_keys: frozenset[str] | None = None,
) -> SpiPeerReferenceCoverageReport:
    """Count shared-clock applicability and component-peer duplicate coverage."""
    rule_id: Literal["bus.spi_peer_reference_review"] = "bus.spi_peer_reference_review"
    resolved_mode = rule_modes.mode_for(rule_id)
    entries = tuple(
        SpiClockPeerCoverage(
            clock_net=bus.clock_net,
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
                if candidate_clock_keys is not None
                and bus.disposition in {"SPLIT_REFERENCE_REVIEW", "PARTIAL_SPLIT_REFERENCE_REVIEW"}
                and bus.clock_net.casefold() not in candidate_clock_keys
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
    status: Literal["NO_SHARED_CLOCK_PEERS", "INCOMPLETE", "EVALUATED"] = (
        "NO_SHARED_CLOCK_PEERS"
        if not entries
        else "INCOMPLETE"
        if incomplete_count
        else "EVALUATED"
    )
    candidate_sources = tuple(
        _candidate_source(bus)
        for bus in scan.buses
        if bus.disposition in {"SPLIT_REFERENCE_REVIEW", "PARTIAL_SPLIT_REFERENCE_REVIEW"}
        and (candidate_clock_keys is None or bus.clock_net.casefold() in candidate_clock_keys)
    )
    return SpiPeerReferenceCoverageReport(
        rule_id=rule_id,
        status=status,
        mode=resolved_mode,
        netlist_sha256=netlist_sha256,
        recognized_endpoint_count=scan.recognized_endpoint_count,
        shared_clock_bus_count=len(entries),
        common_reference_bus_count=sum(item.disposition == "COMMON_REFERENCE" for item in entries),
        incomplete_reference_bus_count=incomplete_count,
        split_reference_bus_count=split_count,
        candidate_group_count=candidate_count,
        component_peer_covered_bus_count=sum(
            item.disposition == "COMPONENT_PEER_REVIEW_COVERS" for item in entries
        ),
        entries=entries,
        candidate_sources=candidate_sources,
    )


def _candidate_source(bus: SpiClockPeerBus) -> SpiPeerReferenceCandidateSource:
    """Retain exact endpoint assignments for one split-reference SPI clock."""
    if bus.disposition == "SPLIT_REFERENCE_REVIEW":
        disposition: Literal["SPLIT_REFERENCE_REVIEW", "PARTIAL_SPLIT_REFERENCE_REVIEW"] = (
            "SPLIT_REFERENCE_REVIEW"
        )
    elif bus.disposition == "PARTIAL_SPLIT_REFERENCE_REVIEW":
        disposition = "PARTIAL_SPLIT_REFERENCE_REVIEW"
    else:
        raise ValueError("SPI source rows require a reportable split-reference candidate")
    return SpiPeerReferenceCandidateSource(
        clock_net=bus.clock_net,
        endpoints=tuple(
            SpiPeerReferenceEndpointEvidence(
                reference=endpoint.reference,
                clock_pin=endpoint.clock_pin,
                clock_type=endpoint.clock_type,
                clock_net=endpoint.clock_net,
                reference_net=endpoint.reference_net,
                reference_pins=tuple(
                    SpiPeerReferencePinEvidence(
                        pin=pin.pin,
                        function=pin.function,
                        electrical_type=pin.electrical_type,
                        net=pin.net,
                    )
                    for pin in endpoint.reference_pins
                ),
            )
            for endpoint in bus.endpoints
        ),
        incomplete_references=bus.incomplete_references,
        disposition=disposition,
    )
