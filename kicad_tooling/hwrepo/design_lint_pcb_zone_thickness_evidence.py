"""Typed evidence for reviewed zone minimum thickness settings."""

from dataclasses import dataclass

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .pcb_drc_board_settings import SourceBoundPcbBoardSettings
from .pcb_zone_thickness_models import PcbZoneThicknessRequirement
from .pcb_zone_thickness_source import configured_zone_thicknesses

RULE_ID = "pcb.zone_thickness_below_minimum"


@dataclass(frozen=True, slots=True)
class ZoneThicknessEvidence:
    source: SourceBoundPcbBoardSettings
    requirement: PcbZoneThicknessRequirement
    configured_nm: int

    def __post_init__(self) -> None:
        thicknesses = configured_zone_thicknesses(self.source.document)
        if (
            self.source.kicad_version not in {"10.0.0", "10.0.5"}
            or thicknesses.get(self.requirement.zone_uuid.casefold()) != self.configured_nm
            or self.configured_nm >= self.requirement.minimum_thickness_nm
        ):
            raise ValueError(
                "Zone minimum thickness evidence requires a source-bound undersized setting"
            )


def project_zone_thickness(source: ZoneThicknessEvidence) -> CandidateEvidenceProjection:
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "source_path": (source.source.board_path,),
            "source_sha256": (source.source.source_sha256,),
            "kicad_version": (source.source.kicad_version,),
            "zone_uuid": (source.requirement.zone_uuid,),
            "configured_thickness_nm": (str(source.configured_nm),),
            "required_minimum_nm": (str(source.requirement.minimum_thickness_nm),),
        },
    )


@dataclass(frozen=True, slots=True)
class ZoneThicknessCandidate(Candidate):
    source_evidence: ZoneThicknessEvidence

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_zone_thickness(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Zone minimum thickness fields must match source-bound evidence")
