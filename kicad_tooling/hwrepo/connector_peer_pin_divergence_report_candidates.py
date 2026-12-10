"""Capture and rebuild generic connector peer assignment divergence reports."""

from __future__ import annotations

from .connector_peer_candidate_evidence import (
    ConnectorPeerPinAssignmentCandidate,
    connector_peer_pin_assignment_divergence_message,
    connector_peer_pin_assignment_divergence_subject,
)
from .connector_peer_pin_assignment_outlier_source_models import (
    ConnectorPeerPinAssignmentEvidenceRow,
)
from .connector_peer_pin_divergence_report_models import (
    ConnectorPeerPinAssignmentDivergenceCandidateSource,
)
from .connector_peer_pin_scan import ConnectorPeerPinAssignmentDivergence


def connector_peer_pin_assignment_divergence_report_source(
    candidate: ConnectorPeerPinAssignmentCandidate,
) -> ConnectorPeerPinAssignmentDivergenceCandidateSource:
    """Retain the assigned peer pins and reviewed identity behind one divergence."""
    if candidate.rule_id != "connector.peer_pin_assignment_divergence":
        raise ValueError("Connector divergence report rows require typed divergence evidence")
    match candidate.source_evidence:
        case ConnectorPeerPinAssignmentDivergence() as source:
            pass
        case _:
            raise ValueError("Connector divergence report rows require typed divergence evidence")
    return ConnectorPeerPinAssignmentDivergenceCandidateSource(
        symbol=source.symbol,
        pin_number=source.pin_number,
        assignments=tuple(
            ConnectorPeerPinAssignmentEvidenceRow(pin=pin, assignments=tuple(nets))
            for pin, nets in source.assignments.items()
        ),
        missing_function_pins=source.missing_function_pins,
        peer_assignment_group=source.peer_assignment_group,
        peer_assignment_basis=source.peer_assignment_basis,
        peer_identity_basis=source.peer_identity_basis,
        peer_identity=source.peer_identity,
        peer_symbols=source.peer_symbols,
        common_anchor_pin_numbers=source.common_anchor_pin_numbers,
    )


def connector_peer_pin_assignment_divergence_report_candidate(
    source: ConnectorPeerPinAssignmentDivergenceCandidateSource,
) -> ConnectorPeerPinAssignmentCandidate:
    """Rebuild the live candidate and stable projection from retained source rows."""
    source_evidence = ConnectorPeerPinAssignmentDivergence(
        symbol=source.symbol,
        pin_number=source.pin_number,
        assignments={item.pin: item.assignments for item in source.assignments},
        missing_function_pins=source.missing_function_pins,
        peer_assignment_group=source.peer_assignment_group,
        peer_assignment_basis=source.peer_assignment_basis,
        peer_identity_basis=source.peer_identity_basis,
        peer_identity=source.peer_identity,
        peer_symbols=source.peer_symbols,
        common_anchor_pin_numbers=source.common_anchor_pin_numbers,
    )
    return ConnectorPeerPinAssignmentCandidate.from_source_evidence(
        source_evidence,
        subject=connector_peer_pin_assignment_divergence_subject(source_evidence),
        message=connector_peer_pin_assignment_divergence_message(source_evidence),
    )
