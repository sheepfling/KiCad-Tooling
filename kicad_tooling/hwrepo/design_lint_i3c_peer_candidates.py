"""Translate I3C shared-bus reference observations into review candidates."""

from __future__ import annotations

from .design_lint_i3c_peer_candidate_evidence import (
    I3cPeerReferenceCandidate,
    I3cPeerReferenceFindingEvidence,
)
from .design_lint_types import Candidate
from .i3c_peer_reference_scan import I3cPeerReferenceScan, scan_i3c_peer_references
from .netlist_contract_models import NetlistContract
from .peer_reference_candidate_suppression import (
    component_peer_return_reference_evidence,
    component_peer_review_covers_references,
)


def i3c_peer_reference_candidates(
    observed: NetlistContract,
    scan: I3cPeerReferenceScan | None = None,
    component_peer_findings: tuple[Candidate, ...] = (),
) -> tuple[Candidate, ...]:
    """Review split explicit references on exact shared I3C signal-net pairs."""
    reference_scan = scan or scan_i3c_peer_references(observed)
    component_peer_return_evidence = component_peer_return_reference_evidence(
        component_peer_findings
    )
    found: list[Candidate] = []
    for bus in reference_scan.reviews:
        endpoints = tuple((item.reference, item.reference_pins) for item in bus.endpoints)
        if component_peer_review_covers_references(endpoints, component_peer_return_evidence):
            continue
        references = tuple(item.reference for item in bus.endpoints)
        found.append(
            I3cPeerReferenceCandidate.from_source_evidence(
                I3cPeerReferenceFindingEvidence(reference_scan, bus),
                subject=f"SDA {bus.sda_net} / SCL {bus.scl_net}: {', '.join(references)}",
                message=(
                    "Fitted ICs share the same native I3C SDA and SCL nets, and at least two "
                    "peers have explicit reference pins on separate nets. Review the approved "
                    "reference or bond policy; this heuristic does not require common grounding "
                    "or prove a physical return path."
                ),
            )
        )
    return tuple(found)
