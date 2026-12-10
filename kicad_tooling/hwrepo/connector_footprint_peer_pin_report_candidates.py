"""Capture and replay generic connector footprint-peer report candidates."""

from __future__ import annotations

from .connector_footprint_peer_coverage_models import (
    ConnectorFootprintPeerAssignmentSource,
    ConnectorFootprintPeerPinCandidateSource,
)
from .connector_footprint_peer_pin_types import (
    ConnectorFootprintPeerPinAllOpen,
    ConnectorFootprintPeerPinDivergence,
    ConnectorFootprintPeerPinOpenOutlier,
)
from .design_lint_connector_footprint_candidate_evidence import (
    ConnectorFootprintPeerPinCandidate,
    connector_footprint_peer_pin_candidate,
    project_connector_footprint_peer_pin_evidence,
)

_REPORT_RULE_IDS = frozenset(
    {
        "connector.footprint_peer_pin_assignment_divergence",
        "connector.footprint_peer_pin_open_outlier",
        "connector.footprint_peer_pin_all_open",
    }
)


def connector_footprint_peer_pin_report_source(
    candidate: ConnectorFootprintPeerPinCandidate,
) -> ConnectorFootprintPeerPinCandidateSource:
    """Retain the typed native assignment rows behind a generic peer finding."""
    source = candidate.source_evidence
    projection = project_connector_footprint_peer_pin_evidence(source)
    if candidate.rule_id not in _REPORT_RULE_IDS or candidate.rule_id != projection.rule_id:
        raise ValueError("Footprint-peer report rows require a supported generic candidate")
    pin_electrical_type: str | None = None
    match source:
        case ConnectorFootprintPeerPinDivergence():
            rule_id = "connector.footprint_peer_pin_assignment_divergence"
        case ConnectorFootprintPeerPinOpenOutlier():
            rule_id = "connector.footprint_peer_pin_open_outlier"
            pin_electrical_type = source.pin_electrical_type
        case ConnectorFootprintPeerPinAllOpen():
            rule_id = "connector.footprint_peer_pin_all_open"
        case _:
            raise ValueError(
                "Footprint-peer report rows require a supported generic candidate rule"
            )
    return ConnectorFootprintPeerPinCandidateSource(
        rule_id=rule_id,
        value=source.value,
        footprint=source.footprint,
        pin_number=source.pin_number,
        pin_function=source.pin_function,
        pin_electrical_type=pin_electrical_type,
        assignments=tuple(
            ConnectorFootprintPeerAssignmentSource(pin=pin, assignments=nets)
            for pin, nets in source.assignments.items()
        ),
        symbols=source.symbols,
        common_anchor_pin_numbers=source.common_anchor_pin_numbers,
        peer_assignment_group=source.peer_assignment_group,
        peer_assignment_basis=source.peer_assignment_basis,
    )


def connector_footprint_peer_pin_report_candidate(
    source: ConnectorFootprintPeerPinCandidateSource,
) -> ConnectorFootprintPeerPinCandidate:
    """Rebuild one report candidate through the live footprint evidence owner."""
    assignments = {item.pin: item.assignments for item in source.assignments}
    match source.rule_id:
        case "connector.footprint_peer_pin_assignment_divergence":
            candidate_source = ConnectorFootprintPeerPinDivergence(
                footprint=source.footprint,
                value=source.value,
                pin_number=source.pin_number,
                pin_function=source.pin_function,
                assignments=assignments,
                symbols=source.symbols,
                common_anchor_pin_numbers=source.common_anchor_pin_numbers,
                peer_assignment_group=source.peer_assignment_group,
                peer_assignment_basis=source.peer_assignment_basis,
            )
        case "connector.footprint_peer_pin_open_outlier":
            if source.pin_electrical_type is None:
                raise ValueError("Footprint-peer open-outlier source requires its electrical type")
            candidate_source = ConnectorFootprintPeerPinOpenOutlier(
                footprint=source.footprint,
                value=source.value,
                pin_number=source.pin_number,
                pin_function=source.pin_function,
                pin_electrical_type=source.pin_electrical_type,
                assignments=assignments,
                open_pins=tuple(pin for pin, nets in assignments.items() if not nets),
                symbols=source.symbols,
                common_anchor_pin_numbers=source.common_anchor_pin_numbers,
                peer_assignment_group=source.peer_assignment_group,
                peer_assignment_basis=source.peer_assignment_basis,
            )
        case "connector.footprint_peer_pin_all_open":
            candidate_source = ConnectorFootprintPeerPinAllOpen(
                footprint=source.footprint,
                value=source.value,
                pin_number=source.pin_number,
                pin_function=source.pin_function,
                assignments=assignments,
                symbols=source.symbols,
                common_anchor_pin_numbers=source.common_anchor_pin_numbers,
                peer_assignment_group=source.peer_assignment_group,
                peer_assignment_basis=source.peer_assignment_basis,
            )
    candidate = connector_footprint_peer_pin_candidate(candidate_source)
    if candidate.rule_id != source.rule_id:
        raise ValueError("Footprint-peer source rule must match its candidate projection")
    return candidate
