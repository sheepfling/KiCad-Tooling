"""Source-bound evidence for partially open peer power-input findings."""

from __future__ import annotations

from dataclasses import dataclass

from .component_peer_pin_scan import PeerPinAssignmentOutlier, PeerPinAssignmentScan
from .component_power_input_peer_scan import scan_component_peer_power_input_open_assignments
from .design_lint_component_peer_candidate_evidence import (
    NamedPowerInputOpenEvidence,
    project_power_input_peer_evidence,
)
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract


@dataclass(frozen=True, slots=True)
class ComponentPowerInputOpenAssignmentScan:
    """One power-input peer scan bound to the netlist captured before analysis."""

    observed: NetlistContract
    declared_references: tuple[str, ...]
    scan: PeerPinAssignmentScan
    source_netlist_json: str

    @classmethod
    def capture(
        cls,
        observed: NetlistContract,
        scan: PeerPinAssignmentScan,
        declared_references: tuple[str, ...] = (),
    ) -> ComponentPowerInputOpenAssignmentScan:
        """Bind an existing scan to the current normalized source."""
        source_netlist_json = observed.model_dump_json()
        current_scan = scan_component_peer_power_input_open_assignments(
            observed,
            declared_references,
        )
        if observed.model_dump_json() != source_netlist_json:
            raise ValueError("Power-input peer scan source changed during capture")
        if current_scan != scan:
            raise ValueError("Power-input peer scan does not match its current source netlist")
        return cls(observed, declared_references, scan, source_netlist_json)

    def validate_current_source(self) -> None:
        """Reject scan evidence after its mutable normalized netlist changes."""
        if self.observed.model_dump_json() != self.source_netlist_json:
            raise ValueError("Power-input peer scan evidence is stale against its source netlist")


def capture_component_power_input_open_scan(
    observed: NetlistContract,
    scan: PeerPinAssignmentScan,
    declared_references: tuple[str, ...] = (),
) -> ComponentPowerInputOpenAssignmentScan:
    """Bind one existing peer scan to its current source and declarations."""
    return ComponentPowerInputOpenAssignmentScan.capture(
        observed,
        scan,
        declared_references,
    )


@dataclass(frozen=True, slots=True)
class ComponentPowerInputOpenAssignmentEvidence:
    """One open-pin finding that belongs to the exact source scan."""

    scan: ComponentPowerInputOpenAssignmentScan
    finding: PeerPinAssignmentOutlier

    def __post_init__(self) -> None:
        self.validate_current_source()

    def validate_current_source(self) -> None:
        """Check source freshness and finding identity membership in the scan."""
        self.scan.validate_current_source()
        if not any(self.finding is current for current in self.scan.scan.outliers):
            raise ValueError("Power-input open finding must belong to its exact source scan")


def project_component_power_input_open_evidence(
    source: ComponentPowerInputOpenAssignmentEvidence,
) -> CandidateEvidenceProjection:
    """Project stable public fields only while the exact native source is current."""
    source.validate_current_source()
    projection = project_power_input_peer_evidence(NamedPowerInputOpenEvidence(source.finding))
    if projection.rule_id != "component.peer_power_input_open_assignment":
        raise ValueError("Power-input open scan requires a partially open peer finding")
    return projection


@dataclass(frozen=True, slots=True)
class ComponentPowerInputOpenCandidate(Candidate):
    """Internal REVIEW candidate retaining its exact peer scan and source."""

    source_evidence: ComponentPowerInputOpenAssignmentEvidence

    @classmethod
    def from_scan(
        cls,
        scan: ComponentPowerInputOpenAssignmentScan,
        finding: PeerPinAssignmentOutlier,
        *,
        subject: str,
        message: str,
    ) -> ComponentPowerInputOpenCandidate:
        """Build a candidate from a finding in its exact captured source scan."""
        source_evidence = ComponentPowerInputOpenAssignmentEvidence(scan, finding)
        projection = project_component_power_input_open_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_component_power_input_open_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Power-input open evidence must match its source projection")
