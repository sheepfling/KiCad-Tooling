"""Typed connector footprint-peer sources and stable finding projections."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TypeAlias

from .connector_footprint_peer_pin_types import (
    ConnectorFootprintPeerPinAllOpen,
    ConnectorFootprintPeerPinDivergence,
    ConnectorFootprintPeerPinOpenOutlier,
    ConnectorFootprintPeerPinScan,
)
from .connector_identity import pin_function_is_generic
from .design_lint_types import Candidate, CandidateEvidenceProjection

ConnectorFootprintPeerPinCandidateEvidence: TypeAlias = (
    ConnectorFootprintPeerPinDivergence
    | ConnectorFootprintPeerPinOpenOutlier
    | ConnectorFootprintPeerPinAllOpen
)
ConnectorFootprintPeerPinScannedFinding: TypeAlias = (
    ConnectorFootprintPeerPinDivergence | ConnectorFootprintPeerPinOpenOutlier
)

_SCAN_BOUND_RULE_IDS = frozenset(
    {
        "connector.footprint_peer_pin_assignment_divergence",
        "connector.footprint_peer_pin_open_outlier",
    }
)


def project_connector_footprint_peer_pin_evidence(
    source: ConnectorFootprintPeerPinCandidateEvidence,
) -> CandidateEvidenceProjection:
    """Project a typed footprint-peer scan record to its established report fields."""
    _require_peer_scope(source)
    evidence: dict[str, tuple[str, ...]] = {
        "value": (source.value,),
        "footprint": (source.footprint,),
        "pin_number": (source.pin_number,),
        "pin_function": (source.pin_function,),
        "assignments": _formatted_assignments(source),
    }

    if isinstance(source, ConnectorFootprintPeerPinDivergence):
        if not source.common_anchor_pin_numbers or any(
            not nets for nets in source.assignments.values()
        ):
            raise ValueError("Footprint-peer divergence requires assigned peers and an anchor")
        if len(set(source.assignments.values())) < 2:
            raise ValueError("Footprint-peer divergence requires different assignments")
        evidence.update(
            {
                "symbols": source.symbols,
                "common_anchor_pin_numbers": source.common_anchor_pin_numbers,
            }
        )
        rule_id = "connector.footprint_peer_pin_assignment_divergence"
    elif isinstance(source, ConnectorFootprintPeerPinOpenOutlier):
        if not pin_function_is_generic(source.pin_function):
            raise ValueError("Generic footprint-peer open evidence requires a generic pin function")
        expected_open_pins = tuple(pin for pin, nets in source.assignments.items() if not nets)
        if (
            not source.common_anchor_pin_numbers
            or not expected_open_pins
            or not any(source.assignments.values())
            or source.open_pins != expected_open_pins
        ):
            raise ValueError("Footprint-peer open evidence must match anchored open assignments")
        evidence.update(
            {
                "open_pins": source.open_pins,
                "symbols": source.symbols,
                "common_anchor_pin_numbers": source.common_anchor_pin_numbers,
            }
        )
        rule_id = "connector.footprint_peer_pin_open_outlier"
    else:
        if not pin_function_is_generic(source.pin_function):
            raise ValueError("Generic footprint-peer all-open evidence requires a generic pin")
        if (
            not source.common_anchor_pin_numbers
            or not source.assignments
            or any(source.assignments.values())
        ):
            raise ValueError("Footprint-peer all-open evidence requires open peers and an anchor")
        evidence.update(
            {
                "open_pins": tuple(source.assignments),
                "symbols": source.symbols,
                "common_anchor_pin_numbers": source.common_anchor_pin_numbers,
            }
        )
        rule_id = "connector.footprint_peer_pin_all_open"

    evidence.update(_peer_assignment_scope(source))
    return CandidateEvidenceProjection(rule_id=rule_id, evidence=evidence)


@dataclass(frozen=True, slots=True)
class ConnectorFootprintPeerPinCandidate(Candidate):
    """Internal finding that retains its immutable footprint-peer scan record."""

    source_evidence: ConnectorFootprintPeerPinCandidateEvidence
    scan_evidence: ConnectorFootprintPeerPinScanEvidence | None = None

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: ConnectorFootprintPeerPinCandidateEvidence,
        *,
        subject: str,
        message: str,
    ) -> ConnectorFootprintPeerPinCandidate:
        projection = project_connector_footprint_peer_pin_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    @classmethod
    def from_scan(
        cls,
        scan: ConnectorFootprintPeerPinScan,
        finding: ConnectorFootprintPeerPinScannedFinding,
        *,
        subject: str,
        message: str,
    ) -> ConnectorFootprintPeerPinCandidate:
        """Build a divergence or open-outlier candidate from its exact peer scan."""
        scan_evidence = ConnectorFootprintPeerPinScanEvidence(scan, finding)
        projection = project_connector_footprint_peer_pin_scan_evidence(scan_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=finding,
            scan_evidence=scan_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_connector_footprint_peer_pin_evidence(self.source_evidence)
        if projection.rule_id in _SCAN_BOUND_RULE_IDS:
            if self.scan_evidence is None or self.scan_evidence.finding is not self.source_evidence:
                raise ValueError("Footprint-peer finding requires its exact source scan")
            projection = project_connector_footprint_peer_pin_scan_evidence(self.scan_evidence)
        elif self.scan_evidence is not None:
            raise ValueError("Only footprint-peer divergence candidates retain this scan evidence")
        if self.rule_id != projection.rule_id:
            raise ValueError("Connector footprint-peer rule must match its source evidence")
        if self.evidence != projection.evidence:
            raise ValueError("Connector footprint-peer evidence must match its typed projection")


@dataclass(frozen=True, slots=True)
class ConnectorFootprintPeerPinScanEvidence:
    """One generic peer finding bound to its exact source scan."""

    scan: ConnectorFootprintPeerPinScan
    finding: ConnectorFootprintPeerPinScannedFinding

    def __post_init__(self) -> None:
        self.validate_current_source()

    def validate_current_source(self) -> None:
        """Check source freshness and exact finding membership in the scan."""
        self.scan.source.validate_current_source()
        if isinstance(self.finding, ConnectorFootprintPeerPinDivergence):
            findings = self.scan.divergences
        else:
            findings = self.scan.open_outliers
        if not any(self.finding is current for current in findings):
            raise ValueError("Footprint-peer finding must belong to its exact source scan")


def project_connector_footprint_peer_pin_scan_evidence(
    source: ConnectorFootprintPeerPinScanEvidence,
) -> CandidateEvidenceProjection:
    """Project a generic peer finding only while its exact source scan is current."""
    source.validate_current_source()
    projection = project_connector_footprint_peer_pin_evidence(source.finding)
    if projection.rule_id not in _SCAN_BOUND_RULE_IDS:
        raise ValueError("Footprint-peer source scan requires a supported generic finding")
    return projection


def _formatted_assignments(
    source: ConnectorFootprintPeerPinCandidateEvidence,
) -> tuple[str, ...]:
    return tuple(
        f"{pin}={','.join(nets) if nets else '<unassigned>'}"
        for pin, nets in source.assignments.items()
    )


def _peer_assignment_scope(
    source: ConnectorFootprintPeerPinCandidateEvidence,
) -> dict[str, tuple[str, ...]]:
    if (source.peer_assignment_group is None) != (not source.peer_assignment_basis):
        raise ValueError("Scoped footprint-peer findings require their reviewed basis")
    if source.peer_assignment_group is None:
        return {}
    return {
        "peer_assignment_group": (source.peer_assignment_group,),
        "peer_assignment_basis": source.peer_assignment_basis,
    }


def _require_peer_scope(source: ConnectorFootprintPeerPinCandidateEvidence) -> None:
    if not source.assignments or not source.symbols:
        raise ValueError("Footprint-peer evidence requires assignments and peer symbols")
