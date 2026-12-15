"""Typed source-bound evidence for silkscreen clearance rule coverage."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Literal, TypeAlias

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .model_primitives import Digest
from .pcb_drc_rule_parser import NativeRuleConstraint, native_constraints
from .pcb_drc_source_evidence import BoundDrcEvidence
from .pcb_silkscreen_clearance_minimum_models import PcbSilkscreenClearanceMinimumMap

PcbSilkscreenClearanceRuleId: TypeAlias = Literal[
    "pcb.silkscreen_clearance_minimum_underconfigured"
]
RULE_ID: PcbSilkscreenClearanceRuleId = "pcb.silkscreen_clearance_minimum_underconfigured"


@dataclass(frozen=True, slots=True)
class PcbSilkscreenClearanceFindingEvidence:
    """Authored minimum, matching DRC declarations, and exact source-bound receipts."""

    requirement: PcbSilkscreenClearanceMinimumMap
    source: BoundDrcEvidence
    kicad_version: str
    coverage_issue: str

    def __post_init__(self) -> None:
        if not self.coverage_issue.strip():
            raise ValueError("Silkscreen-clearance finding requires a coverage issue")
        if self.source.rules_sha256 is None and self.source.rules_source:
            raise ValueError("Absent native DRC rules cannot carry parsed source text")

    @property
    def rule_id(self) -> PcbSilkscreenClearanceRuleId:
        return RULE_ID

    @property
    def map_sha256(self) -> Digest:
        return hashlib.sha256(self.requirement.model_dump_json().encode("utf-8")).hexdigest()

    @property
    def constraints(self) -> tuple[NativeRuleConstraint, ...]:
        return native_constraints(self.source.rules_source)


def project_pcb_silkscreen_clearance_evidence(
    source: PcbSilkscreenClearanceFindingEvidence,
) -> CandidateEvidenceProjection:
    """Project requirement, observed rule records, and hashes into stable evidence fields."""
    matching = tuple(
        item
        for item in source.constraints
        if item.rule_name.casefold() == source.requirement.rule_name.casefold()
    )
    evidence = {
        "requirement_basis": (source.requirement.basis,),
        "requirement_map_sha256": (source.map_sha256,),
        "rule_name": (source.requirement.rule_name,),
        "expected_minimum_silkscreen_clearance_nm": (
            str(source.requirement.minimum_silkscreen_clearance_nm),
        ),
        "observed_conditions": tuple(
            sorted({item.condition or "<unconditional>" for item in matching})
        ),
        "observed_layers": tuple(sorted({item.layer or "<all-layers>" for item in matching})),
        "observed_constraint_bounds": tuple(
            sorted(f"{item.name}:min={item.minimum_nm};max={item.maximum_nm}" for item in matching)
        ),
        "observed_severities": tuple(sorted({item.severity or "<default>" for item in matching})),
        "project_path": (source.source.project_path,),
        "project_sha256": (source.source.project_sha256,),
        "rules_path": (source.source.rules_path,),
        "rules_sha256": (source.source.rules_sha256 or "<rules-file-absent>",),
        "board_path": (source.source.board_path,),
        "board_sha256": (source.source.board_sha256,),
        "native_drc_path": (source.source.native_drc_path,),
        "native_drc_sha256": (source.source.native_drc_sha256,),
        "native_drc_kicad_version": (source.kicad_version,),
        "native_summary_path": (source.source.native_summary_path,),
        "native_summary_sha256": (source.source.native_summary_sha256,),
        "coverage_issue": (source.coverage_issue,),
    }
    return CandidateEvidenceProjection(rule_id=RULE_ID, evidence=evidence)


@dataclass(frozen=True, slots=True)
class PcbSilkscreenClearanceCandidate(Candidate):
    """Review candidate retaining typed source-bound DRC coverage evidence."""

    source_evidence: PcbSilkscreenClearanceFindingEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: PcbSilkscreenClearanceFindingEvidence,
        *,
        subject: str,
        message: str,
    ) -> PcbSilkscreenClearanceCandidate:
        projection = project_pcb_silkscreen_clearance_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_pcb_silkscreen_clearance_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Silkscreen-clearance fields must match their source-bound projection")
