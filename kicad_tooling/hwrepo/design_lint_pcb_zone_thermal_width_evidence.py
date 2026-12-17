"""Typed evidence for reviewed zone thermal bridge width settings."""

from dataclasses import dataclass

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .pcb_drc_board_settings import SourceBoundPcbBoardSettings
from .pcb_zone_thermal_width_models import PcbZoneThermalWidthRequirement
from .pcb_zone_thermal_width_source import configured_zone_thermal_widths

RULE_ID = "pcb.zone_thermal_bridge_width_below_minimum"


@dataclass(frozen=True, slots=True)
class ZoneThermalWidthEvidence:
    source: SourceBoundPcbBoardSettings
    requirement: PcbZoneThermalWidthRequirement
    configured_nm: int

    def __post_init__(self) -> None:
        widths = configured_zone_thermal_widths(self.source.document)
        if (
            self.source.kicad_version not in {"10.0.0", "10.0.5"}
            or widths.get(self.requirement.zone_uuid.casefold()) != self.configured_nm
            or self.configured_nm >= self.requirement.minimum_width_nm
        ):
            raise ValueError(
                "Zone thermal width evidence requires a source-bound undersized setting"
            )


def project_zone_thermal_width(source: ZoneThermalWidthEvidence) -> CandidateEvidenceProjection:
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "source_path": (source.source.board_path,),
            "source_sha256": (source.source.source_sha256,),
            "kicad_version": (source.source.kicad_version,),
            "zone_uuid": (source.requirement.zone_uuid,),
            "configured_width_nm": (str(source.configured_nm),),
            "required_minimum_nm": (str(source.requirement.minimum_width_nm),),
        },
    )


@dataclass(frozen=True, slots=True)
class ZoneThermalWidthCandidate(Candidate):
    source_evidence: ZoneThermalWidthEvidence

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_zone_thermal_width(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Zone thermal width fields must match source-bound evidence")
