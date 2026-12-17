"""Source-bound evidence for native physical_hole_clearance rule coverage."""

from dataclasses import dataclass
from typing import Literal

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .evidence import digest_bytes
from .pcb_drc_source_evidence import BoundDrcEvidence
from .pcb_physical_hole_rule_models import PcbPhysicalHoleClearanceRuleMap

RULE_ID: Literal["pcb.physical_hole_clearance_rule_underconfigured"] = (
    "pcb.physical_hole_clearance_rule_underconfigured"
)


@dataclass(frozen=True, slots=True)
class PhysicalHoleClearanceRuleEvidence:
    source: BoundDrcEvidence
    requirement: PcbPhysicalHoleClearanceRuleMap
    version: str
    issue: str

    def __post_init__(self) -> None:
        if self.version not in {"10.0.0", "10.0.5"} or not self.issue.strip():
            raise ValueError(
                "PhysicalHoleClearance evidence requires a reviewed version and coverage issue"
            )


def project_physical_hole_clearance_rule(
    source: PhysicalHoleClearanceRuleEvidence,
) -> CandidateEvidenceProjection:
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "project_path": (source.source.project_path,),
            "project_sha256": (source.source.project_sha256,),
            "board_sha256": (source.source.board_sha256,),
            "rules_path": (source.source.rules_path,),
            "rules_sha256": (source.source.rules_sha256 or "ABSENT",),
            "native_summary_sha256": (source.source.native_summary_sha256,),
            "native_drc_sha256": (source.source.native_drc_sha256,),
            "kicad_version": (source.version,),
            "requirement_map_sha256": (
                digest_bytes(source.requirement.model_dump_json().encode()),
            ),
            "requirement_basis": (source.requirement.basis,),
            "rule_name": (source.requirement.rule_name,),
            "minimum_clearance_nm": (str(source.requirement.minimum_clearance_nm),),
            "coverage_issue": (source.issue,),
        },
    )


@dataclass(frozen=True, slots=True)
class PhysicalHoleClearanceRuleCandidate(Candidate):
    source_evidence: PhysicalHoleClearanceRuleEvidence

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_physical_hole_clearance_rule(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError(
                "PhysicalHoleClearance fields must match their source-bound projection"
            )
