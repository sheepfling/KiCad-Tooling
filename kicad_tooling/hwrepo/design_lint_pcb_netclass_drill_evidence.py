"""Source-bound evidence for net-class drill defaults below board floors."""

from dataclasses import dataclass, field
from typing import Literal

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .pcb_drc_project_settings import SourceBoundPcbDrcProjectSettings
from .pcb_netclass_drill_floor import NetclassDrillBelowFloor, netclass_drills_below_floor

RULE_ID: Literal["pcb.netclass_via_drill_below_minimum"] = "pcb.netclass_via_drill_below_minimum"


@dataclass(frozen=True, slots=True)
class NetclassDrillScan:
    source: SourceBoundPcbDrcProjectSettings
    drills: tuple[NetclassDrillBelowFloor, ...] = field(init=False)
    members: frozenset[NetclassDrillBelowFloor] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        if self.source.kicad_version not in {"10.0.0", "10.0.5"}:
            raise ValueError("Net-class drill evidence requires a reviewed KiCad version")
        drills = netclass_drills_below_floor(self.source.document)
        object.__setattr__(self, "drills", drills)
        object.__setattr__(self, "members", frozenset(drills))


@dataclass(frozen=True, slots=True)
class NetclassDrillEvidence:
    scan: NetclassDrillScan
    drill: NetclassDrillBelowFloor

    def __post_init__(self) -> None:
        if self.drill not in self.scan.members:
            raise ValueError("Net-class drill must match source evidence")


def _projection(source: NetclassDrillEvidence) -> CandidateEvidenceProjection:
    project, drill = source.scan.source, source.drill
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "source_path": (project.project_path,),
            "source_sha256": (project.source_sha256,),
            "kicad_version": (project.kicad_version,),
            "netclass": (drill.name,),
            "via_kind": (drill.via_kind,),
            "minimum_nm": (str(drill.minimum_nm),),
            "drill_nm": (str(drill.drill_nm),),
        },
    )


def _subject(source: NetclassDrillEvidence) -> str:
    return f"{source.scan.source.project_path}#netclass {source.drill.name!r} {source.drill.via_kind} via drill"


def _message(source: NetclassDrillEvidence) -> str:
    return (
        "The explicit via drill is below its board-wide minimum. Review the "
        "net-class drill default and applicable custom rules. This check does not measure placed vias or "
        "establish fabrication tolerances."
    )


@dataclass(frozen=True, slots=True)
class NetclassDrillCandidate(Candidate):
    source_evidence: NetclassDrillEvidence

    @classmethod
    def from_source(cls, source: NetclassDrillEvidence) -> "NetclassDrillCandidate":
        projection = _projection(source)
        return cls(
            projection.rule_id, _subject(source), _message(source), projection.evidence, source
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = _projection(self.source_evidence)
        if (
            self.rule_id != projection.rule_id
            or self.subject != _subject(self.source_evidence)
            or self.message != _message(self.source_evidence)
            or self.evidence != projection.evidence
        ):
            raise ValueError("Net-class drill fields must match source evidence")
