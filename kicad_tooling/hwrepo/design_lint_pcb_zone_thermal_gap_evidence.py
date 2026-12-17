"""Typed evidence for reviewed zone thermal gap settings."""

from dataclasses import dataclass

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .pcb_drc_board_settings import SourceBoundPcbBoardSettings
from .pcb_zone_thermal_gap_models import PcbZoneThermalGapRequirement
from .pcb_zone_thermal_gap_source import configured_zone_thermal_gaps

RULE_ID = "pcb.zone_thermal_gap_below_minimum"


@dataclass(frozen=True, slots=True)
class ZoneThermalGapEvidence:
    source: SourceBoundPcbBoardSettings
    requirement: PcbZoneThermalGapRequirement
    configured_nm: int

    def __post_init__(self) -> None:
        gaps = configured_zone_thermal_gaps(self.source.document)
        if (
            self.source.kicad_version not in {"10.0.0", "10.0.5"}
            or gaps.get(self.requirement.zone_uuid.casefold()) != self.configured_nm
            or self.configured_nm >= self.requirement.minimum_gap_nm
        ):
            raise ValueError("Zone thermal gap evidence requires a source-bound undersized setting")


def project_zone_thermal_gap(source: ZoneThermalGapEvidence) -> CandidateEvidenceProjection:
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "source_path": (source.source.board_path,),
            "source_sha256": (source.source.source_sha256,),
            "kicad_version": (source.source.kicad_version,),
            "zone_uuid": (source.requirement.zone_uuid,),
            "configured_gap_nm": (str(source.configured_nm),),
            "required_minimum_nm": (str(source.requirement.minimum_gap_nm),),
        },
    )


@dataclass(frozen=True, slots=True)
class ZoneThermalGapCandidate(Candidate):
    source_evidence: ZoneThermalGapEvidence

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_zone_thermal_gap(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Zone thermal gap fields must match source-bound evidence")
