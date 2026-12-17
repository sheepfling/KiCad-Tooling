"""Typed evidence for reviewed zone hatch smoothing value settings."""

from dataclasses import dataclass

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .pcb_drc_board_settings import SourceBoundPcbBoardSettings
from .pcb_zone_hatch_smoothing_value_models import PcbZoneHatchSmoothingValueRequirement
from .pcb_zone_hatch_smoothing_value_source import (
    configured_zone_hatch_smoothing_values,
)

RULE_ID = "pcb.zone_hatch_smoothing_value_mismatch"


@dataclass(frozen=True, slots=True)
class ZoneHatchSmoothingValueEvidence:
    source: SourceBoundPcbBoardSettings
    requirement: PcbZoneHatchSmoothingValueRequirement
    configured_ppm: int

    def __post_init__(self) -> None:
        levels = configured_zone_hatch_smoothing_values(self.source.document)
        if (
            self.source.kicad_version not in {"10.0.0", "10.0.5"}
            or levels.get(self.requirement.zone_uuid.casefold()) != self.configured_ppm
            or self.configured_ppm == self.requirement.value_ppm
        ):
            raise ValueError(
                "Zone hatch smoothing value evidence requires a source-bound mismatched setting"
            )


def project_zone_hatch_smoothing_value(
    source: ZoneHatchSmoothingValueEvidence,
) -> CandidateEvidenceProjection:
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "source_path": (source.source.board_path,),
            "source_sha256": (source.source.source_sha256,),
            "kicad_version": (source.source.kicad_version,),
            "zone_uuid": (source.requirement.zone_uuid,),
            "configured_ppm": (str(source.configured_ppm),),
            "required_ppm": (str(source.requirement.value_ppm),),
        },
    )


@dataclass(frozen=True, slots=True)
class ZoneHatchSmoothingValueCandidate(Candidate):
    source_evidence: ZoneHatchSmoothingValueEvidence

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_zone_hatch_smoothing_value(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Zone hatch smoothing value fields must match source-bound evidence")
