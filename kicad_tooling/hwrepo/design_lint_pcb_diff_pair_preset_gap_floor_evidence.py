"""Source-bound evidence for differential-pair preset gaps below the board floor."""

from dataclasses import dataclass, field
from typing import Literal

from .design_lint_pcb_settings_candidate import validate_pcb_settings_candidate
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .pcb_diff_pair_preset_gap_floor import (
    DiffPairPresetGapBelowFloor,
    diff_pair_preset_gaps_below_floor,
)
from .pcb_drc_project_settings import SourceBoundPcbDrcProjectSettings

RULE_ID: Literal["pcb.diff_pair_preset_gap_below_minimum"] = (
    "pcb.diff_pair_preset_gap_below_minimum"
)


@dataclass(frozen=True, slots=True)
class DiffPairPresetGapFloorScan:
    source: SourceBoundPcbDrcProjectSettings
    presets: tuple[DiffPairPresetGapBelowFloor, ...] = field(init=False)
    members: frozenset[DiffPairPresetGapBelowFloor] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        if self.source.kicad_version not in {"10.0.0", "10.0.5"}:
            raise ValueError("Differential-pair preset evidence requires a reviewed KiCad version")
        presets = diff_pair_preset_gaps_below_floor(self.source.document)
        object.__setattr__(self, "presets", presets)
        object.__setattr__(self, "members", frozenset(presets))


@dataclass(frozen=True, slots=True)
class DiffPairPresetGapFloorEvidence:
    scan: DiffPairPresetGapFloorScan
    preset: DiffPairPresetGapBelowFloor

    def __post_init__(self) -> None:
        if self.preset not in self.scan.members:
            raise ValueError("Differential-pair preset must match source evidence")


def _projection(source: DiffPairPresetGapFloorEvidence) -> CandidateEvidenceProjection:
    project, preset = source.scan.source, source.preset
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "source_path": (project.project_path,),
            "source_sha256": (project.source_sha256,),
            "kicad_version": (project.kicad_version,),
            "gap_nm": (str(preset.gap_nm),),
            "minimum_nm": (str(preset.minimum_nm),),
        },
    )


def _subject(source: DiffPairPresetGapFloorEvidence) -> str:
    return (
        f"{source.scan.source.project_path}#differential-pair gap preset {source.preset.gap_nm} nm"
    )


def _message(source: DiffPairPresetGapFloorEvidence) -> str:
    return (
        f"The explicit differential-pair gap preset ({source.preset.gap_nm} nm) is below the board "
        f"minimum ({source.preset.minimum_nm} nm). Review the routing preset "
        "and applicable custom rules. This check does not measure routed copper."
    )


@dataclass(frozen=True, slots=True)
class DiffPairPresetGapFloorCandidate(Candidate):
    source_evidence: DiffPairPresetGapFloorEvidence

    @classmethod
    def from_source(
        cls, source: DiffPairPresetGapFloorEvidence
    ) -> "DiffPairPresetGapFloorCandidate":
        projection = _projection(source)
        return cls(
            projection.rule_id, _subject(source), _message(source), projection.evidence, source
        )

    def __post_init__(self) -> None:
        source = self.source_evidence
        validate_pcb_settings_candidate(
            self, _projection(source), _subject(source), _message(source)
        )
