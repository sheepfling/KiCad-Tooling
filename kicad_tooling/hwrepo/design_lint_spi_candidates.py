"""Translate SPI chip-select bias observations."""

from __future__ import annotations

from .design_lint_spi_bias_candidate_evidence import (
    SpiBiasCandidate,
    SpiBiasFindingEvidence,
)
from .design_lint_spi_peer_candidate_evidence import (
    SpiPeerReferenceCandidate,
    SpiPeerReferenceFindingEvidence,
)
from .design_lint_types import Candidate
from .netlist_contract_models import NetlistContract
from .peer_reference_assignments import PeerReferencePinAssignment
from .spi_bias_heuristics import spi_active_low_chip_selects_without_pullups
from .spi_participants import SpiRosterContext
from .spi_peer_reference_models import (
    SpiPeerReferenceCandidateSource,
    SpiPeerReferenceCoverageReport,
)
from .spi_peer_reference_scan import (
    SpiClockEndpoint,
    SpiClockPeerBus,
    SpiPeerReferenceScan,
    scan_spi_peer_references,
)


def spi_bias_candidates(
    observed: NetlistContract,
    roster: SpiRosterContext | None = None,
) -> tuple[Candidate, ...]:
    """Build SPI chip-select bias review prompts."""
    found: list[Candidate] = []
    analysis = roster.analysis if roster is not None and roster.state == "required" else None
    for gap in spi_active_low_chip_selects_without_pullups(observed, analysis):
        found.append(
            SpiBiasCandidate.from_source_evidence(
                SpiBiasFindingEvidence(gap),
                subject=f"{gap.net}: active-low SPI chip-select bias",
                message=(
                    "This assigned active-low chip-select input has no visible 1 kΩ–100 kΩ "
                    "resistor path to a recognized positive rail. Review the device's reset-time "
                    "state and any internal or off-board bias; the pin name alone does not "
                    "establish that an external pull-up is required."
                ),
            )
        )
    return tuple(found)


def spi_peer_reference_candidates(
    observed: NetlistContract,
    scan: SpiPeerReferenceScan | None = None,
    component_peer_findings: tuple[Candidate, ...] = (),
) -> tuple[SpiPeerReferenceCandidate, ...]:
    """Build split-reference prompts not already covered by component-peer review."""
    reference_scan = scan or scan_spi_peer_references(observed)
    return _spi_peer_reference_candidates_from_scan(reference_scan, component_peer_findings)


def spi_peer_reference_candidates_from_coverage(
    coverage: SpiPeerReferenceCoverageReport,
) -> tuple[SpiPeerReferenceCandidate, ...]:
    """Rebuild SPI candidates from exact report-retained source rows."""
    if coverage.candidate_sources is None:
        raise ValueError("SPI peer-reference candidate source rows are not available")
    scan = SpiPeerReferenceScan(
        recognized_endpoint_count=coverage.recognized_endpoint_count,
        buses=tuple(_spi_bus_from_source(source) for source in coverage.candidate_sources),
    )
    return _spi_peer_reference_candidates_from_scan(scan, ())


def _spi_peer_reference_candidates_from_scan(
    reference_scan: SpiPeerReferenceScan,
    component_peer_findings: tuple[Candidate, ...],
) -> tuple[SpiPeerReferenceCandidate, ...]:
    """Project SPI review clocks, applying component-peer duplicate coverage."""
    component_reference_assignments: set[tuple[str, str]] = set()
    for finding in component_peer_findings:
        if (
            finding.rule_id != "component.peer_power_pin_assignment_divergence"
            or finding.evidence.get("peer_role") != ("ground/return",)
        ):
            continue
        for pin, nets in finding.evidence.items():
            if "." not in pin or len(nets) != 1:
                continue
            component_reference_assignments.add((pin.casefold(), nets[0].casefold()))

    found: list[SpiPeerReferenceCandidate] = []
    for bus in reference_scan.reviews:
        expected_assignments = {
            (pin.pin.casefold(), pin.net.casefold())
            for endpoint in bus.endpoints
            for pin in endpoint.reference_pins
        }
        if (
            bus.disposition == "SPLIT_REFERENCE_REVIEW"
            and expected_assignments
            and expected_assignments <= component_reference_assignments
            and len({net for _, net in expected_assignments}) > 1
        ):
            continue

        found.append(_spi_peer_reference_candidate(reference_scan, bus))
    return tuple(found)


def _spi_peer_reference_candidate(
    scan: SpiPeerReferenceScan,
    bus: SpiClockPeerBus,
) -> SpiPeerReferenceCandidate:
    """Project one SPI review with its exact source scan and stable wording."""
    references = tuple(item.reference for item in bus.endpoints)
    return SpiPeerReferenceCandidate.from_source_evidence(
        SpiPeerReferenceFindingEvidence(scan, bus),
        subject=f"SCK {bus.clock_net}: {', '.join(references)}",
        message=(
            "Fitted ICs share the same native SPI clock net, and at least two peers "
            "have explicit reference pins on separate nets. Review the approved "
            "reference, isolation, or bond policy; this heuristic does not require "
            "a common return or prove a physical return path."
        ),
    )


def _spi_bus_from_source(source: SpiPeerReferenceCandidateSource) -> SpiClockPeerBus:
    """Restore one validated source row as the native SPI scan representation."""
    return SpiClockPeerBus(
        clock_net=source.clock_net,
        endpoints=tuple(
            SpiClockEndpoint(
                reference=endpoint.reference,
                clock_pin=endpoint.clock_pin,
                clock_type=endpoint.clock_type,
                clock_net=endpoint.clock_net,
                reference_net=endpoint.reference_net,
                reference_pins=tuple(
                    PeerReferencePinAssignment(
                        pin=pin.pin,
                        function=pin.function,
                        electrical_type=pin.electrical_type,
                        net=pin.net,
                    )
                    for pin in endpoint.reference_pins
                ),
            )
            for endpoint in source.endpoints
        ),
        incomplete_references=source.incomplete_references,
        disposition=source.disposition,
    )
