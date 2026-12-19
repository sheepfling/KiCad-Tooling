"""Source-bound evidence for net-class differential-pair widths below the board floor."""

from dataclasses import dataclass, field
from typing import Literal

from .design_lint_pcb_settings_candidate import validate_pcb_settings_candidate
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .pcb_drc_project_settings import SourceBoundPcbDrcProjectSettings
from .pcb_netclass_diff_pair_width import (
    NetclassDiffPairWidthBelowFloor,
    netclass_diff_pair_widths_below_floor,
)

RULE_ID: Literal["pcb.netclass_diff_pair_width_below_minimum"] = (
    "pcb.netclass_diff_pair_width_below_minimum"
)


@dataclass(frozen=True, slots=True)
class NetclassDiffPairWidthScan:
    source: SourceBoundPcbDrcProjectSettings
    widths: tuple[NetclassDiffPairWidthBelowFloor, ...] = field(init=False)
    members: frozenset[NetclassDiffPairWidthBelowFloor] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        if self.source.kicad_version not in {"10.0.0", "10.0.5"}:
            raise ValueError("Net-class width evidence requires a reviewed KiCad version")
        widths = netclass_diff_pair_widths_below_floor(self.source.document)
        object.__setattr__(self, "widths", widths)
        object.__setattr__(self, "members", frozenset(widths))


@dataclass(frozen=True, slots=True)
class NetclassDiffPairWidthEvidence:
    scan: NetclassDiffPairWidthScan
    width: NetclassDiffPairWidthBelowFloor

    def __post_init__(self) -> None:
        if self.width not in self.scan.members:
            raise ValueError("Net-class width must match source evidence")


def _projection(source: NetclassDiffPairWidthEvidence) -> CandidateEvidenceProjection:
    project, width = source.scan.source, source.width
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "source_path": (project.project_path,),
            "source_sha256": (project.source_sha256,),
            "kicad_version": (project.kicad_version,),
            "netclass": (width.name,),
            "width_nm": (str(width.width_nm),),
            "minimum_nm": (str(width.minimum_nm),),
        },
    )


def _subject(source: NetclassDiffPairWidthEvidence) -> str:
    return (
        f"{source.scan.source.project_path}#netclass {source.width.name!r} differential-pair width"
    )


def _message(source: NetclassDiffPairWidthEvidence) -> str:
    return (
        f"The explicit differential-pair width ({source.width.width_nm} nm) is below the board "
        f"minimum ({source.width.minimum_nm} nm). Review the net-class routing default "
        "and applicable custom rules. This check does not measure routed copper."
    )


@dataclass(frozen=True, slots=True)
class NetclassDiffPairWidthCandidate(Candidate):
    source_evidence: NetclassDiffPairWidthEvidence

    @classmethod
    def from_source(cls, source: NetclassDiffPairWidthEvidence) -> "NetclassDiffPairWidthCandidate":
        projection = _projection(source)
        return cls(
            projection.rule_id, _subject(source), _message(source), projection.evidence, source
        )

    def __post_init__(self) -> None:
        source = self.source_evidence
        validate_pcb_settings_candidate(
            self, _projection(source), _subject(source), _message(source)
        )
