"""Source-bound evidence for via presets with nonpositive annuli."""

from dataclasses import dataclass, field
from typing import Literal

from .design_lint_pcb_settings_candidate import validate_pcb_settings_candidate
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .pcb_drc_project_settings import SourceBoundPcbDrcProjectSettings
from .pcb_via_preset_annulus import (
    NonpositiveViaPreset,
    nonpositive_via_presets,
)

RULE_ID: Literal["pcb.via_preset_nonpositive_annulus"] = "pcb.via_preset_nonpositive_annulus"


@dataclass(frozen=True, slots=True)
class ViaPresetAnnulusScan:
    source: SourceBoundPcbDrcProjectSettings
    presets: tuple[NonpositiveViaPreset, ...] = field(init=False)
    members: frozenset[NonpositiveViaPreset] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        if self.source.kicad_version not in {"10.0.0", "10.0.5"}:
            raise ValueError("Via preset evidence requires a reviewed KiCad version")
        presets = nonpositive_via_presets(self.source.document)
        object.__setattr__(self, "presets", presets)
        object.__setattr__(self, "members", frozenset(presets))


@dataclass(frozen=True, slots=True)
class ViaPresetAnnulusEvidence:
    scan: ViaPresetAnnulusScan
    preset: NonpositiveViaPreset

    def __post_init__(self) -> None:
        if self.preset not in self.scan.members:
            raise ValueError("Via preset must match source evidence")


def _projection(source: ViaPresetAnnulusEvidence) -> CandidateEvidenceProjection:
    project, preset = source.scan.source, source.preset
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "source_path": (project.project_path,),
            "source_sha256": (project.source_sha256,),
            "kicad_version": (project.kicad_version,),
            "diameter_nm": (str(preset.diameter_nm),),
            "drill_nm": (str(preset.drill_nm),),
        },
    )


def _subject(source: ViaPresetAnnulusEvidence) -> str:
    return f"{source.scan.source.project_path}#via preset {source.preset.diameter_nm}/{source.preset.drill_nm} nm"


def _message(source: ViaPresetAnnulusEvidence) -> str:
    return (
        "The explicit via preset diameter is no larger than its drill. Review the routing "
        "preset. This check does not measure placed vias or fabrication tolerances."
    )


@dataclass(frozen=True, slots=True)
class ViaPresetAnnulusCandidate(Candidate):
    source_evidence: ViaPresetAnnulusEvidence

    @classmethod
    def from_source(cls, source: ViaPresetAnnulusEvidence) -> "ViaPresetAnnulusCandidate":
        projection = _projection(source)
        return cls(
            projection.rule_id, _subject(source), _message(source), projection.evidence, source
        )

    def __post_init__(self) -> None:
        source = self.source_evidence
        validate_pcb_settings_candidate(
            self, _projection(source), _subject(source), _message(source)
        )
