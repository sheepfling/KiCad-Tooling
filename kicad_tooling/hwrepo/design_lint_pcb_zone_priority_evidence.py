"""Typed source-bound zone priority evidence."""

from dataclasses import dataclass

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .pcb_drc_board_settings import SourceBoundPcbBoardSettings
from .pcb_zone_priority_models import PcbZonePriorityRequirement
from .pcb_zone_priority_source import configured_zone_priorities

RULE_ID = "pcb.zone_priority_mismatch"


@dataclass(frozen=True, slots=True)
class ZonePriorityEvidence:
    source: SourceBoundPcbBoardSettings
    requirement: PcbZonePriorityRequirement
    configured: int

    def __post_init__(self) -> None:
        modes = configured_zone_priorities(self.source.document)
        if (
            self.source.kicad_version not in {"10.0.0", "10.0.5"}
            or modes.get(self.requirement.zone_uuid.casefold()) != self.configured
            or self.configured == self.requirement.priority
        ):
            raise ValueError("Zone priority evidence requires a source-bound mismatch")


def project_zone_priority(source: ZonePriorityEvidence) -> CandidateEvidenceProjection:
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "source_path": (source.source.board_path,),
            "source_sha256": (source.source.source_sha256,),
            "kicad_version": (source.source.kicad_version,),
            "zone_uuid": (source.requirement.zone_uuid,),
            "configured_priority": (str(source.configured),),
            "required_priority": (str(source.requirement.priority),),
        },
    )


@dataclass(frozen=True, slots=True)
class ZonePriorityCandidate(Candidate):
    source_evidence: ZonePriorityEvidence

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_zone_priority(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Zone priority fields must match source-bound evidence")
