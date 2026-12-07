"""Typed, source-bound evidence for required board-only PCB references."""

from __future__ import annotations

from dataclasses import dataclass

from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .pcb_component_inventory_models import (
    PcbComponentInventoryCoverageReport,
    PcbComponentInventorySourceReceipt,
)
from .pcb_required_board_only_reference_models import (
    PcbRequiredBoardOnlyReferenceCoverage,
    PcbRequiredBoardOnlyReferenceMismatch,
)

RULE_ID: DesignLintRuleId = "pcb.required_board_only_reference"


@dataclass(frozen=True, slots=True)
class PcbRequiredBoardOnlyReferenceEvidence:
    """One exact requirement mismatch and its source-bound native receipt."""

    observation: PcbRequiredBoardOnlyReferenceMismatch
    coverage: PcbRequiredBoardOnlyReferenceCoverage
    receipt: PcbComponentInventorySourceReceipt


def project_required_board_only_reference_evidence(
    source: PcbRequiredBoardOnlyReferenceEvidence,
) -> CandidateEvidenceProjection:
    """Project the authored requirement and exact source evidence to a finding."""
    item = source.observation
    coverage = source.coverage
    receipt = source.receipt
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "reference": (item.reference,),
            "basis": (item.basis,),
            "violations": item.violations,
            "expected_footprint": (item.expected_footprint,),
            "schematic_footprint": (
                () if item.schematic_footprint is None else (item.schematic_footprint,)
            ),
            "board_footprint": (() if item.board_footprint is None else (item.board_footprint,)),
            "hole_mismatches": tuple(
                mismatch.model_dump_json(exclude_none=True) for mismatch in item.hole_mismatches
            ),
            "requirement_map_sha256": (coverage.map_sha256 or "unavailable",),
            "netlist_sha256": (receipt.netlist_sha256 or "unavailable",),
            "board_path": (receipt.board_path or "unavailable",),
            "board_sha256": (receipt.board_sha256 or "unavailable",),
            "snapshot_sha256": (receipt.snapshot_sha256 or "unavailable",),
            "snapshot_schema": (receipt.snapshot_schema or "unavailable",),
            "kicad_version": (receipt.kicad_version or "unavailable",),
            "image": (receipt.image or "unavailable",),
            "probe_sha256": (receipt.probe_sha256 or "unavailable",),
        },
    )


@dataclass(frozen=True, slots=True)
class PcbRequiredBoardOnlyReferenceCandidate(Candidate):
    """Finding retaining one authored board-only reference mismatch."""

    source_evidence: PcbRequiredBoardOnlyReferenceEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: PcbRequiredBoardOnlyReferenceEvidence,
        *,
        subject: str,
        message: str,
    ) -> PcbRequiredBoardOnlyReferenceCandidate:
        projection = project_required_board_only_reference_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_required_board_only_reference_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Board-only reference finding must match its typed evidence")


@dataclass(frozen=True, slots=True)
class PcbBlockedRequiredBoardOnlyReferenceEvidence:
    """Blocked coverage with the parent native inventory source identity."""

    report: PcbComponentInventoryCoverageReport

    def __post_init__(self) -> None:
        coverage = self.report.required_board_only_reference_coverage
        if coverage.status != "BLOCKED":
            raise ValueError("Blocked board-only evidence requires BLOCKED coverage")


def project_blocked_required_board_only_reference_evidence(
    source: PcbBlockedRequiredBoardOnlyReferenceEvidence,
) -> CandidateEvidenceProjection:
    """Project a missing-evidence state without implying a clean comparison."""
    report = source.report
    coverage = report.required_board_only_reference_coverage
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "coverage_issue": (coverage.issue or "unavailable",),
            "requirement_map_sha256": (
                () if coverage.map_sha256 is None else (coverage.map_sha256,)
            ),
            "netlist_sha256": (() if report.netlist_sha256 is None else (report.netlist_sha256,)),
            "board_path": (() if report.board_path is None else (report.board_path,)),
            "board_sha256": (() if report.board_sha256 is None else (report.board_sha256,)),
            "snapshot_sha256": (
                () if report.snapshot_sha256 is None else (report.snapshot_sha256,)
            ),
        },
    )


@dataclass(frozen=True, slots=True)
class PcbBlockedRequiredBoardOnlyReferenceCandidate(Candidate):
    """Finding requiring a fix when authored-reference evidence is unavailable."""

    source_evidence: PcbBlockedRequiredBoardOnlyReferenceEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: PcbBlockedRequiredBoardOnlyReferenceEvidence,
        *,
        subject: str,
        message: str,
    ) -> PcbBlockedRequiredBoardOnlyReferenceCandidate:
        projection = project_blocked_required_board_only_reference_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_blocked_required_board_only_reference_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Blocked board-only reference finding must match its evidence")
