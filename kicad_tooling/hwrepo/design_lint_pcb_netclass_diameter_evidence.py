"""Source-bound evidence for net-class via diameters below the board floor."""

from dataclasses import dataclass, field
from typing import Literal

from .design_lint_pcb_settings_candidate import validate_pcb_settings_candidate
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .pcb_drc_project_settings import SourceBoundPcbDrcProjectSettings
from .pcb_netclass_via_diameter import (
    NetclassViaDiameterBelowFloor,
    netclass_via_diameters_below_floor,
)

RULE_ID: Literal["pcb.netclass_via_diameter_below_minimum"] = (
    "pcb.netclass_via_diameter_below_minimum"
)


@dataclass(frozen=True, slots=True)
class NetclassDiameterScan:
    source: SourceBoundPcbDrcProjectSettings
    diameters: tuple[NetclassViaDiameterBelowFloor, ...] = field(init=False)
    members: frozenset[NetclassViaDiameterBelowFloor] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        if self.source.kicad_version not in {"10.0.0", "10.0.5"}:
            raise ValueError("Net-class diameter evidence requires a reviewed KiCad version")
        diameters = netclass_via_diameters_below_floor(self.source.document)
        object.__setattr__(self, "diameters", diameters)
        object.__setattr__(self, "members", frozenset(diameters))


@dataclass(frozen=True, slots=True)
class NetclassDiameterEvidence:
    scan: NetclassDiameterScan
    diameter: NetclassViaDiameterBelowFloor

    def __post_init__(self) -> None:
        if self.diameter not in self.scan.members:
            raise ValueError("Net-class diameter must match source evidence")


def _projection(source: NetclassDiameterEvidence) -> CandidateEvidenceProjection:
    project, diameter = source.scan.source, source.diameter
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "source_path": (project.project_path,),
            "source_sha256": (project.source_sha256,),
            "kicad_version": (project.kicad_version,),
            "netclass": (diameter.name,),
            "diameter_nm": (str(diameter.diameter_nm),),
            "minimum_nm": (str(diameter.minimum_nm),),
        },
    )


def _subject(source: NetclassDiameterEvidence) -> str:
    return f"{source.scan.source.project_path}#netclass {source.diameter.name!r} via diameter"


def _message(source: NetclassDiameterEvidence) -> str:
    return (
        f"The explicit via diameter ({source.diameter.diameter_nm} nm) is below the board "
        f"minimum ({source.diameter.minimum_nm} nm). Review the net-class routing default "
        "and applicable custom rules. This check does not measure placed vias."
    )


@dataclass(frozen=True, slots=True)
class NetclassDiameterCandidate(Candidate):
    source_evidence: NetclassDiameterEvidence

    @classmethod
    def from_source(cls, source: NetclassDiameterEvidence) -> "NetclassDiameterCandidate":
        projection = _projection(source)
        return cls(
            projection.rule_id, _subject(source), _message(source), projection.evidence, source
        )

    def __post_init__(self) -> None:
        source = self.source_evidence
        validate_pcb_settings_candidate(
            self, _projection(source), _subject(source), _message(source)
        )
