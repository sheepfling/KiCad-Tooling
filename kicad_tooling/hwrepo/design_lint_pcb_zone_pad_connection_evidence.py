"""Typed source-bound zone pad connection evidence."""

from dataclasses import dataclass

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .pcb_drc_board_settings import SourceBoundPcbBoardSettings
from .pcb_zone_pad_connection_models import PcbZonePadConnectionRequirement, ZonePadConnectionMode
from .pcb_zone_pad_connection_source import configured_zone_pad_connections

RULE_ID = "pcb.zone_pad_connection_mismatch"


@dataclass(frozen=True, slots=True)
class ZonePadConnectionEvidence:
    source: SourceBoundPcbBoardSettings
    requirement: PcbZonePadConnectionRequirement
    configured: ZonePadConnectionMode

    def __post_init__(self) -> None:
        modes = configured_zone_pad_connections(self.source.document)
        if (
            self.source.kicad_version not in {"10.0.0", "10.0.5"}
            or modes.get(self.requirement.zone_uuid.casefold()) != self.configured
            or self.configured == self.requirement.mode
        ):
            raise ValueError("Zone pad connection evidence requires a source-bound mismatch")


def project_zone_pad_connection(source: ZonePadConnectionEvidence) -> CandidateEvidenceProjection:
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "source_path": (source.source.board_path,),
            "source_sha256": (source.source.source_sha256,),
            "kicad_version": (source.source.kicad_version,),
            "zone_uuid": (source.requirement.zone_uuid,),
            "configured_mode": (source.configured,),
            "required_mode": (source.requirement.mode,),
        },
    )


@dataclass(frozen=True, slots=True)
class ZonePadConnectionCandidate(Candidate):
    source_evidence: ZonePadConnectionEvidence

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_zone_pad_connection(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Zone pad connection fields must match source-bound evidence")
