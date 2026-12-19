"""Source-bound evidence for nonpositive net-class via annuli."""

from dataclasses import dataclass, field
from typing import Literal

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .pcb_drc_project_settings import SourceBoundPcbDrcProjectSettings
from .pcb_netclass_via_annulus import NonpositiveNetclassAnnulus, nonpositive_netclass_annuli

RULE_ID: Literal["pcb.netclass_nonpositive_via_annulus"] = "pcb.netclass_nonpositive_via_annulus"


@dataclass(frozen=True, slots=True)
class NetclassAnnulusScan:
    source: SourceBoundPcbDrcProjectSettings
    annuli: tuple[NonpositiveNetclassAnnulus, ...] = field(init=False)
    members: frozenset[NonpositiveNetclassAnnulus] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        if self.source.kicad_version not in {"10.0.0", "10.0.5"}:
            raise ValueError("Net-class annulus evidence requires a reviewed KiCad version")
        annuli = nonpositive_netclass_annuli(self.source.document)
        object.__setattr__(self, "annuli", annuli)
        object.__setattr__(self, "members", frozenset(annuli))


@dataclass(frozen=True, slots=True)
class NetclassAnnulusEvidence:
    scan: NetclassAnnulusScan
    annulus: NonpositiveNetclassAnnulus

    def __post_init__(self) -> None:
        if self.annulus not in self.scan.members:
            raise ValueError("Net-class annulus must match source evidence")


def _projection(source: NetclassAnnulusEvidence) -> CandidateEvidenceProjection:
    project, annulus = source.scan.source, source.annulus
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "source_path": (project.project_path,),
            "source_sha256": (project.source_sha256,),
            "kicad_version": (project.kicad_version,),
            "netclass": (annulus.name,),
            "via_kind": (annulus.via_kind,),
            "diameter_nm": (str(annulus.diameter_nm),),
            "drill_nm": (str(annulus.drill_nm),),
        },
    )


def _subject(source: NetclassAnnulusEvidence) -> str:
    return f"{source.scan.source.project_path}#netclass {source.annulus.name!r} {source.annulus.via_kind} via"


def _message(source: NetclassAnnulusEvidence) -> str:
    return (
        "The explicit via routing diameter is no larger than its drill. Review the "
        "net-class routing default. This check does not measure placed vias or "
        "establish fabrication tolerances."
    )


@dataclass(frozen=True, slots=True)
class NetclassAnnulusCandidate(Candidate):
    source_evidence: NetclassAnnulusEvidence

    @classmethod
    def from_source(cls, source: NetclassAnnulusEvidence) -> "NetclassAnnulusCandidate":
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
