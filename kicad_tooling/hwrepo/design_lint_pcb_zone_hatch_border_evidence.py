"""Typed evidence for reviewed zone hatch border algorithm settings."""

from dataclasses import dataclass

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .pcb_drc_board_settings import SourceBoundPcbBoardSettings
from .pcb_zone_hatch_border_models import PcbZoneHatchBorderRequirement
from .pcb_zone_hatch_border_source import HatchBorderAlgorithm, configured_zone_hatch_borders

RULE_ID = "pcb.zone_hatch_border_algorithm_mismatch"


@dataclass(frozen=True, slots=True)
class ZoneHatchBorderEvidence:
    source: SourceBoundPcbBoardSettings
    requirement: PcbZoneHatchBorderRequirement
    configured_algorithm: HatchBorderAlgorithm

    def __post_init__(self) -> None:
        algorithms = configured_zone_hatch_borders(self.source.document)
        if (
            self.source.kicad_version not in {"10.0.0", "10.0.5"}
            or algorithms.get(self.requirement.zone_uuid.casefold()) != self.configured_algorithm
            or self.configured_algorithm == self.requirement.algorithm
        ):
            raise ValueError(
                "Zone hatch border algorithm evidence requires a source-bound mismatched setting"
            )


def project_zone_hatch_border(
    source: ZoneHatchBorderEvidence,
) -> CandidateEvidenceProjection:
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "source_path": (source.source.board_path,),
            "source_sha256": (source.source.source_sha256,),
            "kicad_version": (source.source.kicad_version,),
            "zone_uuid": (source.requirement.zone_uuid,),
            "configured_algorithm": (str(source.configured_algorithm),),
            "required_algorithm": (str(source.requirement.algorithm),),
        },
    )


@dataclass(frozen=True, slots=True)
class ZoneHatchBorderCandidate(Candidate):
    source_evidence: ZoneHatchBorderEvidence

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_zone_hatch_border(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Zone hatch border algorithm fields must match source-bound evidence")
