"""Typed evidence for reviewed zone copper clearance settings."""

from dataclasses import dataclass

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .pcb_drc_board_settings import SourceBoundPcbBoardSettings
from .pcb_zone_clearance_models import PcbZoneClearanceRequirement
from .pcb_zone_clearance_source import configured_zone_clearances

RULE_ID = "pcb.zone_clearance_below_minimum"


@dataclass(frozen=True, slots=True)
class ZoneClearanceEvidence:
    source: SourceBoundPcbBoardSettings
    requirement: PcbZoneClearanceRequirement
    configured_nm: int

    def __post_init__(self) -> None:
        clearances = configured_zone_clearances(self.source.document)
        if (
            self.source.kicad_version not in {"10.0.0", "10.0.5"}
            or clearances.get(self.requirement.zone_uuid.casefold()) != self.configured_nm
            or self.configured_nm >= self.requirement.minimum_clearance_nm
        ):
            raise ValueError(
                "Zone copper clearance evidence requires a source-bound undersized setting"
            )


def project_zone_clearance(source: ZoneClearanceEvidence) -> CandidateEvidenceProjection:
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "source_path": (source.source.board_path,),
            "source_sha256": (source.source.source_sha256,),
            "kicad_version": (source.source.kicad_version,),
            "zone_uuid": (source.requirement.zone_uuid,),
            "configured_clearance_nm": (str(source.configured_nm),),
            "required_minimum_nm": (str(source.requirement.minimum_clearance_nm),),
        },
    )


@dataclass(frozen=True, slots=True)
class ZoneClearanceCandidate(Candidate):
    source_evidence: ZoneClearanceEvidence

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_zone_clearance(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Zone copper clearance fields must match source-bound evidence")
