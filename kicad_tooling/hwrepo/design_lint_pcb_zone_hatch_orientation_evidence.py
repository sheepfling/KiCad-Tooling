"""Typed evidence for reviewed zone hatch orientation settings."""

from dataclasses import dataclass

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .pcb_drc_board_settings import SourceBoundPcbBoardSettings
from .pcb_zone_hatch_orientation_models import PcbZoneHatchOrientationRequirement
from .pcb_zone_hatch_orientation_source import configured_zone_hatch_orientations

RULE_ID = "pcb.zone_hatch_orientation_mismatch"


@dataclass(frozen=True, slots=True)
class ZoneHatchOrientationEvidence:
    source: SourceBoundPcbBoardSettings
    requirement: PcbZoneHatchOrientationRequirement
    configured_udeg: int

    def __post_init__(self) -> None:
        orientations = configured_zone_hatch_orientations(self.source.document)
        if (
            self.source.kicad_version not in {"10.0.0", "10.0.5"}
            or orientations.get(self.requirement.zone_uuid.casefold()) != self.configured_udeg
            or self.configured_udeg == self.requirement.orientation_udeg
        ):
            raise ValueError(
                "Zone hatch orientation evidence requires a source-bound mismatched setting"
            )


def project_zone_hatch_orientation(
    source: ZoneHatchOrientationEvidence,
) -> CandidateEvidenceProjection:
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "source_path": (source.source.board_path,),
            "source_sha256": (source.source.source_sha256,),
            "kicad_version": (source.source.kicad_version,),
            "zone_uuid": (source.requirement.zone_uuid,),
            "configured_orientation_udeg": (str(source.configured_udeg),),
            "required_orientation_udeg": (str(source.requirement.orientation_udeg),),
        },
    )


@dataclass(frozen=True, slots=True)
class ZoneHatchOrientationCandidate(Candidate):
    source_evidence: ZoneHatchOrientationEvidence

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_zone_hatch_orientation(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Zone hatch orientation fields must match source-bound evidence")
