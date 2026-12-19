"""Source-bound evidence for net-class routing defaults below the DRC floor."""

from dataclasses import dataclass, field
from typing import Literal

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .pcb_drc_project_settings import SourceBoundPcbDrcProjectSettings
from .pcb_netclass_track_width import NetclassTrackWidth, under_minimum_netclass_track_widths

RULE_ID: Literal["pcb.netclass_track_width_below_minimum"] = (
    "pcb.netclass_track_width_below_minimum"
)


@dataclass(frozen=True, slots=True)
class NetclassWidthScan:
    source: SourceBoundPcbDrcProjectSettings
    widths: tuple[NetclassTrackWidth, ...] = field(init=False)
    members: frozenset[NetclassTrackWidth] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        if self.source.kicad_version not in {"10.0.0", "10.0.5"}:
            raise ValueError("Net-class width evidence requires a reviewed KiCad version")
        widths = under_minimum_netclass_track_widths(self.source.document)
        object.__setattr__(self, "widths", widths)
        object.__setattr__(self, "members", frozenset(widths))


@dataclass(frozen=True, slots=True)
class NetclassWidthEvidence:
    scan: NetclassWidthScan
    width: NetclassTrackWidth

    def __post_init__(self) -> None:
        if self.width not in self.scan.members:
            raise ValueError("Net-class width must match source evidence")


def _projection(source: NetclassWidthEvidence) -> CandidateEvidenceProjection:
    project, width = source.scan.source, source.width
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "source_path": (project.project_path,),
            "source_sha256": (project.source_sha256,),
            "kicad_version": (project.kicad_version,),
            "netclass": (width.name,),
            "routing_width_nm": (str(width.width_nm),),
            "board_minimum_nm": (str(width.minimum_nm),),
        },
    )


def _subject(source: NetclassWidthEvidence) -> str:
    return f"{source.scan.source.project_path}#netclass {source.width.name!r} track width"


def _message(source: NetclassWidthEvidence) -> str:
    return (
        f"The net-class routing default ({source.width.width_nm} nm) is below the explicit "
        f"board-wide DRC minimum ({source.width.minimum_nm} nm). Review the routing default "
        "and applicable custom rules. This check does not measure routed copper."
    )


@dataclass(frozen=True, slots=True)
class NetclassWidthCandidate(Candidate):
    source_evidence: NetclassWidthEvidence

    @classmethod
    def from_source(cls, source: NetclassWidthEvidence) -> "NetclassWidthCandidate":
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
            raise ValueError("Net-class width fields must match source evidence")
