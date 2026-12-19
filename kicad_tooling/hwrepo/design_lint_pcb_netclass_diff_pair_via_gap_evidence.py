"""Source-bound evidence for net-class differential-pair via gaps below the board clearance floor."""

from dataclasses import dataclass, field
from typing import Literal

from .design_lint_pcb_settings_candidate import validate_pcb_settings_candidate
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .pcb_drc_project_settings import SourceBoundPcbDrcProjectSettings
from .pcb_netclass_diff_pair_via_gap import (
    NetclassDiffPairViaGapBelowFloor,
    netclass_diff_pair_via_gaps_below_floor,
)

RULE_ID: Literal["pcb.netclass_diff_pair_via_gap_below_minimum"] = (
    "pcb.netclass_diff_pair_via_gap_below_minimum"
)


@dataclass(frozen=True, slots=True)
class NetclassDiffPairViaGapScan:
    source: SourceBoundPcbDrcProjectSettings
    gaps: tuple[NetclassDiffPairViaGapBelowFloor, ...] = field(init=False)
    members: frozenset[NetclassDiffPairViaGapBelowFloor] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        if self.source.kicad_version not in {"10.0.0", "10.0.5"}:
            raise ValueError("Net-class gap evidence requires a reviewed KiCad version")
        gaps = netclass_diff_pair_via_gaps_below_floor(self.source.document)
        object.__setattr__(self, "gaps", gaps)
        object.__setattr__(self, "members", frozenset(gaps))


@dataclass(frozen=True, slots=True)
class NetclassDiffPairViaGapEvidence:
    scan: NetclassDiffPairViaGapScan
    gap: NetclassDiffPairViaGapBelowFloor

    def __post_init__(self) -> None:
        if self.gap not in self.scan.members:
            raise ValueError("Net-class gap must match source evidence")


def _projection(source: NetclassDiffPairViaGapEvidence) -> CandidateEvidenceProjection:
    project, gap = source.scan.source, source.gap
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "source_path": (project.project_path,),
            "source_sha256": (project.source_sha256,),
            "kicad_version": (project.kicad_version,),
            "netclass": (gap.name,),
            "gap_nm": (str(gap.gap_nm),),
            "minimum_nm": (str(gap.minimum_nm),),
        },
    )


def _subject(source: NetclassDiffPairViaGapEvidence) -> str:
    return (
        f"{source.scan.source.project_path}#netclass {source.gap.name!r} differential-pair via gap"
    )


def _message(source: NetclassDiffPairViaGapEvidence) -> str:
    return (
        f"The explicit differential-pair via gap ({source.gap.gap_nm} nm) is below the board "
        f"minimum ({source.gap.minimum_nm} nm). Review the net-class routing default "
        "and applicable custom rules. This check does not measure routed copper."
    )


@dataclass(frozen=True, slots=True)
class NetclassDiffPairViaGapCandidate(Candidate):
    source_evidence: NetclassDiffPairViaGapEvidence

    @classmethod
    def from_source(
        cls, source: NetclassDiffPairViaGapEvidence
    ) -> "NetclassDiffPairViaGapCandidate":
        projection = _projection(source)
        return cls(
            projection.rule_id, _subject(source), _message(source), projection.evidence, source
        )

    def __post_init__(self) -> None:
        source = self.source_evidence
        validate_pcb_settings_candidate(
            self, _projection(source), _subject(source), _message(source)
        )
