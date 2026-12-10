"""Translate typed digital-peer voltage sources into review candidates."""

from __future__ import annotations

from collections.abc import Iterable

from .design_lint_digital_peer_voltage_candidate_evidence import (
    DigitalPeerVoltageCandidate,
    DigitalPeerVoltageFindingEvidence,
    digital_peer_voltage_finding_evidence,
)
from .design_lint_types import Candidate
from .digital_peer_voltage_types import DigitalPeerVoltageLintContext, DigitalPeerVoltageScan


def digital_peer_voltage_candidate_from_source(
    source: DigitalPeerVoltageFindingEvidence,
) -> Candidate:
    """Build the fixed review wording and evidence projection for one source row."""
    peer = source.peer
    if peer.interface == "SPI":
        subject = f"{peer.output_reference} -> {peer.input_reference}: SPI voltage-domain review"
        message = (
            "Source-bound native pins show an SPI output-capable endpoint and input-capable "
            "peer on one net, while their uniquely identified power-input nets contain "
            "different voltage-explicit labels. Treat those parsed label values as review "
            "clues only. Confirm sourced supply, output, and receiver limits; this prompt "
            "does not establish incompatibility or recommend level translation. A complete "
            "exact digital-peer voltage map is checked separately."
        )
    else:
        subject = f"{peer.output_reference} -> {peer.input_reference}: serial voltage-domain review"
        message = (
            "Source-bound native pins show a UART-like TX output-capable endpoint and "
            "RX input-capable peer on one net, while their uniquely identified power-input "
            "nets contain different voltage-explicit labels. Treat those parsed label values "
            "as review clues only. Confirm sourced supply, output, and receiver limits; this "
            "prompt does not establish incompatibility or recommend level translation. A "
            "complete exact digital-peer voltage map is checked separately."
        )
    return DigitalPeerVoltageCandidate.from_source_evidence(
        source,
        subject=subject,
        message=message,
    )


def digital_peer_voltage_candidates_from_sources(
    sources: Iterable[DigitalPeerVoltageFindingEvidence],
) -> tuple[Candidate, ...]:
    """Reconstruct candidates from report-retained source rows."""
    return tuple(digital_peer_voltage_candidate_from_source(source) for source in sources)


def digital_peer_voltage_candidates(
    peer_voltage_scope: DigitalPeerVoltageLintContext,
    peer_voltage_scan: DigitalPeerVoltageScan,
) -> tuple[Candidate, ...]:
    """Build mapped SPI and serial voltage-domain REVIEW prompts."""
    sources = tuple(
        digital_peer_voltage_finding_evidence(peer, peer_voltage_scope)
        for peer in peer_voltage_scan.reviews
    )
    return digital_peer_voltage_candidates_from_sources(sources)
