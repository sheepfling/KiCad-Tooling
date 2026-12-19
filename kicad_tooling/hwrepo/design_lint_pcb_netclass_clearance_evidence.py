"""Source-bound evidence for net-class copper clearances below the board floor."""

from dataclasses import dataclass, field
from typing import Literal

from .design_lint_pcb_settings_candidate import validate_pcb_settings_candidate
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .pcb_drc_project_settings import SourceBoundPcbDrcProjectSettings
from .pcb_netclass_clearance import (
    NetclassClearanceBelowFloor,
    netclass_clearances_below_floor,
)

RULE_ID: Literal["pcb.netclass_clearance_below_minimum"] = "pcb.netclass_clearance_below_minimum"


@dataclass(frozen=True, slots=True)
class NetclassClearanceScan:
    source: SourceBoundPcbDrcProjectSettings
    clearances: tuple[NetclassClearanceBelowFloor, ...] = field(init=False)
    members: frozenset[NetclassClearanceBelowFloor] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        if self.source.kicad_version not in {"10.0.0", "10.0.5"}:
            raise ValueError("Net-class clearance evidence requires a reviewed KiCad version")
        clearances = netclass_clearances_below_floor(self.source.document)
        object.__setattr__(self, "clearances", clearances)
        object.__setattr__(self, "members", frozenset(clearances))


@dataclass(frozen=True, slots=True)
class NetclassClearanceEvidence:
    scan: NetclassClearanceScan
    clearance: NetclassClearanceBelowFloor

    def __post_init__(self) -> None:
        if self.clearance not in self.scan.members:
            raise ValueError("Net-class clearance must match source evidence")


def _projection(source: NetclassClearanceEvidence) -> CandidateEvidenceProjection:
    project, clearance = source.scan.source, source.clearance
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "source_path": (project.project_path,),
            "source_sha256": (project.source_sha256,),
            "kicad_version": (project.kicad_version,),
            "netclass": (clearance.name,),
            "clearance_nm": (str(clearance.clearance_nm),),
            "minimum_nm": (str(clearance.minimum_nm),),
        },
    )


def _subject(source: NetclassClearanceEvidence) -> str:
    return f"{source.scan.source.project_path}#netclass {source.clearance.name!r} copper clearance"


def _message(source: NetclassClearanceEvidence) -> str:
    return (
        f"The explicit copper clearance ({source.clearance.clearance_nm} nm) is below the board "
        f"minimum ({source.clearance.minimum_nm} nm). Review the net-class routing default "
        "and applicable custom rules. This check does not measure routed copper."
    )


@dataclass(frozen=True, slots=True)
class NetclassClearanceCandidate(Candidate):
    source_evidence: NetclassClearanceEvidence

    @classmethod
    def from_source(cls, source: NetclassClearanceEvidence) -> "NetclassClearanceCandidate":
        projection = _projection(source)
        return cls(
            projection.rule_id, _subject(source), _message(source), projection.evidence, source
        )

    def __post_init__(self) -> None:
        source = self.source_evidence
        validate_pcb_settings_candidate(
            self, _projection(source), _subject(source), _message(source)
        )
