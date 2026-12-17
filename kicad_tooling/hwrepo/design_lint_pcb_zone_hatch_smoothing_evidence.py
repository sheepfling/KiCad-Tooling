"""Typed evidence for reviewed zone hatch smoothing level settings."""

from dataclasses import dataclass

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .pcb_drc_board_settings import SourceBoundPcbBoardSettings
from .pcb_zone_hatch_smoothing_models import PcbZoneHatchSmoothingRequirement
from .pcb_zone_hatch_smoothing_source import (
    HatchSmoothingLevel,
    configured_zone_hatch_smoothing_levels,
)

RULE_ID = "pcb.zone_hatch_smoothing_level_mismatch"


@dataclass(frozen=True, slots=True)
class ZoneHatchSmoothingEvidence:
    source: SourceBoundPcbBoardSettings
    requirement: PcbZoneHatchSmoothingRequirement
    configured_level: HatchSmoothingLevel

    def __post_init__(self) -> None:
        levels = configured_zone_hatch_smoothing_levels(self.source.document)
        if (
            self.source.kicad_version not in {"10.0.0", "10.0.5"}
            or levels.get(self.requirement.zone_uuid.casefold()) != self.configured_level
            or self.configured_level == self.requirement.level
        ):
            raise ValueError(
                "Zone hatch smoothing level evidence requires a source-bound mismatched setting"
            )


def project_zone_hatch_smoothing(
    source: ZoneHatchSmoothingEvidence,
) -> CandidateEvidenceProjection:
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "source_path": (source.source.board_path,),
            "source_sha256": (source.source.source_sha256,),
            "kicad_version": (source.source.kicad_version,),
            "zone_uuid": (source.requirement.zone_uuid,),
            "configured_level": (str(source.configured_level),),
            "required_level": (str(source.requirement.level),),
        },
    )


@dataclass(frozen=True, slots=True)
class ZoneHatchSmoothingCandidate(Candidate):
    source_evidence: ZoneHatchSmoothingEvidence

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_zone_hatch_smoothing(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Zone hatch smoothing level fields must match source-bound evidence")
