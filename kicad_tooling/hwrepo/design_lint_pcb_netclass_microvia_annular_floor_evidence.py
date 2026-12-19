"""Source-bound evidence for net-class annuli below the board floor."""

from dataclasses import dataclass, field
from typing import Literal

from .design_lint_pcb_settings_candidate import validate_pcb_settings_candidate
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .pcb_drc_project_settings import SourceBoundPcbDrcProjectSettings
from .pcb_netclass_microvia_annular_floor import (
    NetclassMicroviaAnnulusBelowFloor,
    netclass_microvia_annuli_below_floor,
)

RULE_ID: Literal["pcb.netclass_microvia_annular_width_below_minimum"] = (
    "pcb.netclass_microvia_annular_width_below_minimum"
)


@dataclass(frozen=True, slots=True)
class NetclassMicroviaAnnularFloorScan:
    source: SourceBoundPcbDrcProjectSettings
    annuli: tuple[NetclassMicroviaAnnulusBelowFloor, ...] = field(init=False)
    members: frozenset[NetclassMicroviaAnnulusBelowFloor] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        if self.source.kicad_version not in {"10.0.0", "10.0.5"}:
            raise ValueError("Net-class annulus evidence requires a reviewed KiCad version")
        annuli = netclass_microvia_annuli_below_floor(self.source.document)
        object.__setattr__(self, "annuli", annuli)
        object.__setattr__(self, "members", frozenset(annuli))


@dataclass(frozen=True, slots=True)
class NetclassMicroviaAnnularFloorEvidence:
    scan: NetclassMicroviaAnnularFloorScan
    annulus: NetclassMicroviaAnnulusBelowFloor

    def __post_init__(self) -> None:
        if self.annulus not in self.scan.members:
            raise ValueError("Net-class annulus must match source evidence")


def _projection(source: NetclassMicroviaAnnularFloorEvidence) -> CandidateEvidenceProjection:
    project, annulus = source.scan.source, source.annulus
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "source_path": (project.project_path,),
            "source_sha256": (project.source_sha256,),
            "kicad_version": (project.kicad_version,),
            "netclass": (annulus.name,),
            "via_kind": ("micro",),
            "diameter_nm": (str(annulus.diameter_nm),),
            "drill_nm": (str(annulus.drill_nm),),
            "minimum_nm": (str(annulus.minimum_nm),),
        },
    )


def _subject(source: NetclassMicroviaAnnularFloorEvidence) -> str:
    return f"{source.scan.source.project_path}#netclass {source.annulus.name!r} microvia annulus"


def _message(source: NetclassMicroviaAnnularFloorEvidence) -> str:
    return (
        "The explicit nominal microvia annulus is below its board-wide minimum. Review the "
        "net-class microvia dimensions and applicable custom rules. This check does not measure placed microvias or "
        "establish fabrication tolerances."
    )


@dataclass(frozen=True, slots=True)
class NetclassMicroviaAnnularFloorCandidate(Candidate):
    source_evidence: NetclassMicroviaAnnularFloorEvidence

    @classmethod
    def from_source(
        cls, source: NetclassMicroviaAnnularFloorEvidence
    ) -> "NetclassMicroviaAnnularFloorCandidate":
        projection = _projection(source)
        return cls(
            projection.rule_id, _subject(source), _message(source), projection.evidence, source
        )

    def __post_init__(self) -> None:
        source = self.source_evidence
        validate_pcb_settings_candidate(
            self, _projection(source), _subject(source), _message(source)
        )
