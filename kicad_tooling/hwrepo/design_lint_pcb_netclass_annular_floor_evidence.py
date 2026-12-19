"""Source-bound evidence for net-class annuli below the board floor."""

from dataclasses import dataclass, field
from typing import Literal

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .pcb_drc_project_settings import SourceBoundPcbDrcProjectSettings
from .pcb_netclass_annular_floor import NetclassAnnulusBelowFloor, netclass_annuli_below_floor

RULE_ID: Literal["pcb.netclass_annular_width_below_minimum"] = (
    "pcb.netclass_annular_width_below_minimum"
)


@dataclass(frozen=True, slots=True)
class NetclassAnnularFloorScan:
    source: SourceBoundPcbDrcProjectSettings
    annuli: tuple[NetclassAnnulusBelowFloor, ...] = field(init=False)
    members: frozenset[NetclassAnnulusBelowFloor] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        if self.source.kicad_version not in {"10.0.0", "10.0.5"}:
            raise ValueError("Net-class annulus evidence requires a reviewed KiCad version")
        annuli = netclass_annuli_below_floor(self.source.document)
        object.__setattr__(self, "annuli", annuli)
        object.__setattr__(self, "members", frozenset(annuli))


@dataclass(frozen=True, slots=True)
class NetclassAnnularFloorEvidence:
    scan: NetclassAnnularFloorScan
    annulus: NetclassAnnulusBelowFloor

    def __post_init__(self) -> None:
        if self.annulus not in self.scan.members:
            raise ValueError("Net-class annulus must match source evidence")


def _projection(source: NetclassAnnularFloorEvidence) -> CandidateEvidenceProjection:
    project, annulus = source.scan.source, source.annulus
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "source_path": (project.project_path,),
            "source_sha256": (project.source_sha256,),
            "kicad_version": (project.kicad_version,),
            "netclass": (annulus.name,),
            "via_kind": ("through",),
            "diameter_nm": (str(annulus.diameter_nm),),
            "drill_nm": (str(annulus.drill_nm),),
            "minimum_nm": (str(annulus.minimum_nm),),
        },
    )


def _subject(source: NetclassAnnularFloorEvidence) -> str:
    return f"{source.scan.source.project_path}#netclass {source.annulus.name!r} through via annulus"


def _message(source: NetclassAnnularFloorEvidence) -> str:
    return (
        "The explicit nominal via annulus is below its board-wide minimum. Review the "
        "net-class via dimensions and applicable custom rules. This check does not measure placed vias or "
        "establish fabrication tolerances."
    )


@dataclass(frozen=True, slots=True)
class NetclassAnnularFloorCandidate(Candidate):
    source_evidence: NetclassAnnularFloorEvidence

    @classmethod
    def from_source(cls, source: NetclassAnnularFloorEvidence) -> "NetclassAnnularFloorCandidate":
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
            raise ValueError("Net-class annulus fields must match source evidence")
