"""Source-bound evidence for via presets below board dimension floors."""

from dataclasses import dataclass, field
from typing import Literal

from .design_lint_pcb_settings_candidate import validate_pcb_settings_candidate
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .pcb_drc_project_settings import SourceBoundPcbDrcProjectSettings
from .pcb_via_preset_annular_floor import (
    ViaPresetAnnularFloor,
    via_preset_annuli_below_floor,
)

RULE_ID: Literal["pcb.via_preset_annular_below_minimum"] = "pcb.via_preset_annular_below_minimum"


@dataclass(frozen=True, slots=True)
class ViaPresetAnnularFloorScan:
    source: SourceBoundPcbDrcProjectSettings
    presets: tuple[ViaPresetAnnularFloor, ...] = field(init=False)
    members: frozenset[ViaPresetAnnularFloor] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        if self.source.kicad_version not in {"10.0.0", "10.0.5"}:
            raise ValueError("Via preset evidence requires a reviewed KiCad version")
        presets = via_preset_annuli_below_floor(self.source.document)
        object.__setattr__(self, "presets", presets)
        object.__setattr__(self, "members", frozenset(presets))


@dataclass(frozen=True, slots=True)
class ViaPresetAnnularFloorEvidence:
    scan: ViaPresetAnnularFloorScan
    preset: ViaPresetAnnularFloor

    def __post_init__(self) -> None:
        if self.preset not in self.scan.members:
            raise ValueError("Via preset must match source evidence")


def _projection(source: ViaPresetAnnularFloorEvidence) -> CandidateEvidenceProjection:
    project, preset = source.scan.source, source.preset
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "source_path": (project.project_path,),
            "source_sha256": (project.source_sha256,),
            "kicad_version": (project.kicad_version,),
            "diameter_nm": (str(preset.diameter_nm),),
            "drill_nm": (str(preset.drill_nm),),
            "minimum_nm": (str(preset.minimum_nm),),
        },
    )


def _subject(source: ViaPresetAnnularFloorEvidence) -> str:
    return f"{source.scan.source.project_path}#via preset {source.preset.diameter_nm}/{source.preset.drill_nm} nm"


def _message(source: ViaPresetAnnularFloorEvidence) -> str:
    return (
        f"The positive nominal via preset annulus is below the board minimum "
        f"({source.preset.minimum_nm} nm). Review the routing preset. "
        "This check does not measure placed vias."
    )


@dataclass(frozen=True, slots=True)
class ViaPresetAnnularFloorCandidate(Candidate):
    source_evidence: ViaPresetAnnularFloorEvidence

    @classmethod
    def from_source(cls, source: ViaPresetAnnularFloorEvidence) -> "ViaPresetAnnularFloorCandidate":
        projection = _projection(source)
        return cls(
            projection.rule_id, _subject(source), _message(source), projection.evidence, source
        )

    def __post_init__(self) -> None:
        source = self.source_evidence
        validate_pcb_settings_candidate(
            self, _projection(source), _subject(source), _message(source)
        )
