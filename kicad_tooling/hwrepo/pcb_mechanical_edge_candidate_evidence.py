"""Typed source evidence and report projection for mechanical-edge DRC findings."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .pcb_drc_rule_parser import NativeRuleConstraint, native_constraints
from .pcb_drc_source_evidence import BoundDrcEvidence
from .pcb_mechanical_edge_models import (
    PcbMechanicalEdgeClearanceMap,
    PcbMechanicalEdgeClearanceRequirement,
)

RULE_ID: DesignLintRuleId = "pcb.mechanical_edge_clearance_rule_coverage"
_EDGE_CONDITION = "B.Layer == 'Edge.Cuts'"


@dataclass(frozen=True, slots=True)
class PcbMechanicalEdgeNativeConstraint:
    """Immutable parsed constraint retained alongside the bound DRC source."""

    rule_name: str
    ordinal: int
    condition: str
    condition_unconditional: bool
    name: str
    minimum_nm: int | None
    maximum_nm: int | None
    issue: str | None
    severity: str | None
    severity_issue: str | None
    layer: str | None

    @classmethod
    def from_native(cls, item: NativeRuleConstraint) -> PcbMechanicalEdgeNativeConstraint:
        return cls(
            rule_name=item.rule_name,
            ordinal=item.ordinal,
            condition=item.condition,
            condition_unconditional=item.condition_unconditional,
            name=item.name,
            minimum_nm=item.minimum_nm,
            maximum_nm=item.maximum_nm,
            issue=item.issue,
            severity=item.severity,
            severity_issue=item.severity_issue,
            layer=item.layer,
        )


@dataclass(frozen=True, slots=True)
class PcbMechanicalEdgeCandidateSource:
    """Retain authored scope, parsed native rules, and their bound source receipt."""

    requirements: PcbMechanicalEdgeClearanceMap
    requirement: PcbMechanicalEdgeClearanceRequirement
    constraints: tuple[PcbMechanicalEdgeNativeConstraint, ...]
    bound_drc: BoundDrcEvidence
    kicad_version: str
    coverage_issue: str

    def __post_init__(self) -> None:
        object.__setattr__(self, "constraints", tuple(self.constraints))
        if self.requirement not in self.requirements.requirements:
            raise ValueError(
                "Mechanical-edge candidate requirement must belong to its authored map"
            )
        parsed_constraints = tuple(
            PcbMechanicalEdgeNativeConstraint.from_native(item)
            for item in native_constraints(self.bound_drc.rules_source)
        )
        if self.constraints != parsed_constraints:
            raise ValueError("Mechanical-edge constraints must match the retained native rules")
        if not self.coverage_issue.strip():
            raise ValueError("Mechanical-edge candidate requires a coverage issue")

    @property
    def map_sha256(self) -> str:
        return hashlib.sha256(self.requirements.model_dump_json().encode("utf-8")).hexdigest()

    @property
    def matching_constraints(self) -> tuple[PcbMechanicalEdgeNativeConstraint, ...]:
        rule_name = self.requirement.rule_name.casefold()
        return tuple(item for item in self.constraints if item.rule_name.casefold() == rule_name)

    @property
    def subject(self) -> str:
        return f"{self.requirement.id}: {self.requirement.courtyard_layer} board-edge rule"

    @property
    def message(self) -> str:
        return (
            f"The project-authored {self.requirement.minimum_clearance_nm} nm minimum for "
            f"{self.requirement.courtyard_layer} courtyard geometry does not have confirmed, "
            f"unambiguous source-bound native DRC coverage: {self.coverage_issue} Review the "
            "custom rule and rerun native DRC. This check verifies rule coverage; KiCad DRC "
            "measures board geometry."
        )


def project_pcb_mechanical_edge_clearance_evidence(
    source: PcbMechanicalEdgeCandidateSource,
) -> CandidateEvidenceProjection:
    """Project the established report fields from retained source records."""
    requirement = source.requirement
    bound = source.bound_drc
    matching = source.matching_constraints
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "requirement_id": (requirement.id,),
            "requirement_basis": (requirement.basis,),
            "map_sha256": (source.map_sha256,),
            "rule_name": (requirement.rule_name,),
            "courtyard_layer": (requirement.courtyard_layer,),
            "expected_condition": (_EDGE_CONDITION,),
            "expected_minimum_clearance_nm": (str(requirement.minimum_clearance_nm),),
            "observed_condition": tuple(sorted({item.condition for item in matching})),
            "observed_layers": tuple(sorted({item.layer or "<missing>" for item in matching})),
            "observed_constraint_bounds": tuple(
                sorted(
                    f"{item.name}:min={item.minimum_nm};max={item.maximum_nm}" for item in matching
                )
            ),
            "observed_severities": tuple(
                sorted({item.severity or "<default>" for item in matching})
            ),
            "source_path": (bound.rules_path,),
            "source_sha256": (bound.rules_sha256 or "<rules-file-absent>",),
            "board_path": (bound.board_path,),
            "board_sha256": (bound.board_sha256,),
            "native_drc_path": (bound.native_drc_path,),
            "native_drc_sha256": (bound.native_drc_sha256,),
            "native_drc_kicad_version": (source.kicad_version,),
            "native_summary_path": (bound.native_summary_path,),
            "native_summary_sha256": (bound.native_summary_sha256,),
            "coverage_issue": (source.coverage_issue,),
        },
    )


@dataclass(frozen=True, slots=True)
class PcbMechanicalEdgeClearanceCandidate(Candidate):
    """Mechanical-edge review candidate checked against its retained sources."""

    source_evidence: PcbMechanicalEdgeCandidateSource

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: PcbMechanicalEdgeCandidateSource,
    ) -> PcbMechanicalEdgeClearanceCandidate:
        projection = project_pcb_mechanical_edge_clearance_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=source_evidence.subject,
            message=source_evidence.message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_pcb_mechanical_edge_clearance_evidence(self.source_evidence)
        if (
            self.rule_id != projection.rule_id
            or self.subject != self.source_evidence.subject
            or self.message != self.source_evidence.message
            or self.evidence != projection.evidence
        ):
            raise ValueError("Mechanical-edge candidate must match its source projection")
