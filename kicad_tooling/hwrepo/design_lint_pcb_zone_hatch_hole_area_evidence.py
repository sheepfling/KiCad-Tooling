"""Typed source-bound zone hatch hole area evidence."""

from dataclasses import dataclass

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .pcb_drc_board_settings import SourceBoundPcbBoardSettings
from .pcb_zone_hatch_hole_area_models import PcbZoneHatchHoleAreaRequirement
from .pcb_zone_hatch_hole_area_source import configured_zone_hatch_hole_areas

RULE_ID = "pcb.zone_hatch_hole_area_below_minimum"


@dataclass(frozen=True, slots=True)
class ZoneHatchHoleAreaEvidence:
    source: SourceBoundPcbBoardSettings
    requirement: PcbZoneHatchHoleAreaRequirement
    configured: int

    def __post_init__(self) -> None:
        modes = configured_zone_hatch_hole_areas(self.source.document)
        if (
            self.source.kicad_version not in {"10.0.0", "10.0.5"}
            or modes.get(self.requirement.zone_uuid.casefold()) != self.configured
            or self.configured >= self.requirement.minimum_area_nm2
        ):
            raise ValueError("Zone hatch hole area evidence requires a source-bound mismatch")


def project_zone_hatch_hole_area(source: ZoneHatchHoleAreaEvidence) -> CandidateEvidenceProjection:
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "source_path": (source.source.board_path,),
            "source_sha256": (source.source.source_sha256,),
            "kicad_version": (source.source.kicad_version,),
            "zone_uuid": (source.requirement.zone_uuid,),
            "configured_area_nm2": (str(source.configured),),
            "required_minimum_nm2": (str(source.requirement.minimum_area_nm2),),
        },
    )


@dataclass(frozen=True, slots=True)
class ZoneHatchHoleAreaCandidate(Candidate):
    source_evidence: ZoneHatchHoleAreaEvidence

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_zone_hatch_hole_area(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Zone hatch hole area fields must match source-bound evidence")
