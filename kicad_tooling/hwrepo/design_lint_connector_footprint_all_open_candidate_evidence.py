"""Typed report projections for named connector contacts open across aliases."""

from __future__ import annotations

from dataclasses import dataclass

from .connector_footprint_all_open_report_candidates import (
    connector_footprint_all_open_report_candidate,
    connector_footprint_all_open_report_source,
    project_connector_footprint_all_open_report_source,
)
from .connector_footprint_all_open_report_models import ConnectorFootprintAllOpenKind
from .connector_footprint_peer_pin_types import (
    SIGNAL_ELECTRICAL_TYPES,
    ConnectorFootprintPeerPinNamedAllOpen,
    ConnectorFootprintPeerPinScan,
)
from .connector_identity import (
    is_named_supply_function,
    is_return_function,
    pin_function_is_generic,
)
from .design_lint_types import Candidate, CandidateEvidenceProjection

__all__ = ["ConnectorFootprintAllOpenCandidate", "ConnectorFootprintAllOpenEvidence"]


@dataclass(frozen=True, slots=True)
class ConnectorFootprintAllOpenEvidence:
    """One named all-open record retained inside its source peer scan."""

    scan: ConnectorFootprintPeerPinScan
    item: ConnectorFootprintPeerPinNamedAllOpen
    kind: ConnectorFootprintAllOpenKind

    def __post_init__(self) -> None:
        if self.item not in self.scan.named_all_open:
            raise ValueError("Named all-open evidence must belong to its current peer scan")
        if (
            not self.item.common_anchor_pin_numbers
            or len(self.item.assignments) < 2
            or any(self.item.assignments.values())
        ):
            raise ValueError("Named all-open evidence requires an anchored open peer group")
        if pin_function_is_generic(self.item.pin_function):
            raise ValueError("Named all-open evidence requires a specific native function")
        electrical_type = self.item.pin_electrical_type.strip().casefold()
        if self.kind == "passive_supply":
            if electrical_type != "passive" or not is_named_supply_function(self.item.pin_function):
                raise ValueError("Passive-supply evidence requires a named supply on a passive pin")
        elif is_named_supply_function(self.item.pin_function) or is_return_function(
            self.item.pin_function
        ):
            raise ValueError("Named all-open evidence cannot classify supply or return pins")
        if self.kind == "power_input" and electrical_type != "power_in":
            raise ValueError("Power-input evidence requires a native power_in pin")
        if self.kind == "power_output" and electrical_type != "power_out":
            raise ValueError("Power-output evidence requires a native power_out pin")
        if self.kind == "signal" and electrical_type not in SIGNAL_ELECTRICAL_TYPES:
            raise ValueError("Signal evidence requires a supported native signal pin type")
        if self.item.peer_assignment_group is None and self.item.peer_assignment_basis:
            raise ValueError("Unscoped peer evidence cannot retain a review basis")
        if self.item.peer_assignment_group is not None and not self.item.peer_assignment_basis:
            raise ValueError("Scoped peer evidence requires its review basis")


def project_connector_footprint_all_open_evidence(
    source: ConnectorFootprintAllOpenEvidence,
) -> CandidateEvidenceProjection:
    """Project the typed scan record into the existing serialized evidence fields."""
    source.__post_init__()
    report_source = connector_footprint_all_open_report_source(
        source.scan, source.item, source.kind
    )
    return project_connector_footprint_all_open_report_source(report_source)


@dataclass(frozen=True, slots=True)
class ConnectorFootprintAllOpenCandidate(Candidate):
    """Candidate projected from one named all-open source scan record."""

    source_evidence: ConnectorFootprintAllOpenEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: ConnectorFootprintAllOpenEvidence,
    ) -> ConnectorFootprintAllOpenCandidate:
        source = connector_footprint_all_open_report_source(
            source_evidence.scan, source_evidence.item, source_evidence.kind
        )
        projected = connector_footprint_all_open_report_candidate(source)
        return cls(
            rule_id=projected.rule_id,
            subject=projected.subject,
            message=projected.message,
            evidence=projected.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        source = connector_footprint_all_open_report_source(
            self.source_evidence.scan,
            self.source_evidence.item,
            self.source_evidence.kind,
        )
        projection = connector_footprint_all_open_report_candidate(source)
        if (
            self.rule_id != projection.rule_id
            or self.subject != projection.subject
            or self.message != projection.message
            or self.evidence != projection.evidence
        ):
            raise ValueError("Footprint all-open fields must match their typed source projection")
