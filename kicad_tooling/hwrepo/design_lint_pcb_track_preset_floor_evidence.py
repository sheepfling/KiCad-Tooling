"""Source-bound evidence for track preset track widths below the board floor."""

from dataclasses import dataclass, field
from typing import Literal

from .design_lint_pcb_settings_candidate import validate_pcb_settings_candidate
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .pcb_drc_project_settings import SourceBoundPcbDrcProjectSettings
from .pcb_track_preset_floor import (
    TrackPresetBelowFloor,
    track_presets_below_floor,
)

RULE_ID: Literal["pcb.track_preset_below_minimum"] = "pcb.track_preset_below_minimum"


@dataclass(frozen=True, slots=True)
class TrackPresetFloorScan:
    source: SourceBoundPcbDrcProjectSettings
    presets: tuple[TrackPresetBelowFloor, ...] = field(init=False)
    members: frozenset[TrackPresetBelowFloor] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        if self.source.kicad_version not in {"10.0.0", "10.0.5"}:
            raise ValueError("Track preset evidence requires a reviewed KiCad version")
        presets = track_presets_below_floor(self.source.document)
        object.__setattr__(self, "presets", presets)
        object.__setattr__(self, "members", frozenset(presets))


@dataclass(frozen=True, slots=True)
class TrackPresetFloorEvidence:
    scan: TrackPresetFloorScan
    preset: TrackPresetBelowFloor

    def __post_init__(self) -> None:
        if self.preset not in self.scan.members:
            raise ValueError("Track preset must match source evidence")


def _projection(source: TrackPresetFloorEvidence) -> CandidateEvidenceProjection:
    project, preset = source.scan.source, source.preset
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "source_path": (project.project_path,),
            "source_sha256": (project.source_sha256,),
            "kicad_version": (project.kicad_version,),
            "width_nm": (str(preset.width_nm),),
            "minimum_nm": (str(preset.minimum_nm),),
        },
    )


def _subject(source: TrackPresetFloorEvidence) -> str:
    return f"{source.scan.source.project_path}#track width preset {source.preset.width_nm} nm"


def _message(source: TrackPresetFloorEvidence) -> str:
    return (
        f"The explicit track width preset ({source.preset.width_nm} nm) is below the board "
        f"minimum ({source.preset.minimum_nm} nm). Review the routing preset "
        "and applicable custom rules. This check does not measure routed copper."
    )


@dataclass(frozen=True, slots=True)
class TrackPresetFloorCandidate(Candidate):
    source_evidence: TrackPresetFloorEvidence

    @classmethod
    def from_source(cls, source: TrackPresetFloorEvidence) -> "TrackPresetFloorCandidate":
        projection = _projection(source)
        return cls(
            projection.rule_id, _subject(source), _message(source), projection.evidence, source
        )

    def __post_init__(self) -> None:
        source = self.source_evidence
        validate_pcb_settings_candidate(
            self, _projection(source), _subject(source), _message(source)
        )
