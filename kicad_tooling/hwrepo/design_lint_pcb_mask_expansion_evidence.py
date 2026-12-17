"""Source-bound evidence for board solder-mask expansion."""

from dataclasses import dataclass
from typing import Literal

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .evidence import digest_bytes
from .pcb_drc_board_settings import SourceBoundPcbBoardSettings
from .pcb_mask_expansion_models import PcbMaskExpansionMap
from .pcb_mask_expansion_source import configured_mask_expansion_nm

RULE_ID: Literal["pcb.mask_expansion_outside_range"] = "pcb.mask_expansion_outside_range"
DEFAULTS = {"10.0.0": 0, "10.0.5": 0}


@dataclass(frozen=True, slots=True)
class MaskExpansionEvidence:
    source: SourceBoundPcbBoardSettings
    requirement: PcbMaskExpansionMap

    @property
    def effective_nm(self) -> int:
        value = configured_mask_expansion_nm(self.source.document)
        return DEFAULTS[self.source.kicad_version] if value is None else value

    def __post_init__(self) -> None:
        if self.source.kicad_version not in DEFAULTS:
            raise ValueError("Mask expansion requires a reviewed KiCad version")
        if self.requirement.accepts(self.effective_nm):
            raise ValueError("Mask expansion evidence requires an out-of-range setting")


def project_mask_expansion(source: MaskExpansionEvidence) -> CandidateEvidenceProjection:
    value = configured_mask_expansion_nm(source.source.document)
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "source_path": (source.source.board_path,),
            "source_sha256": (source.source.source_sha256,),
            "kicad_version": (source.source.kicad_version,),
            "setting_path": ("setup/pad_to_mask_clearance",),
            "requirement_map_sha256": (
                digest_bytes(source.requirement.model_dump_json().encode()),
            ),
            "requirement_basis": (source.requirement.basis,),
            "minimum_expansion_nm": (str(source.requirement.minimum_expansion_nm),),
            "maximum_expansion_nm": (str(source.requirement.maximum_expansion_nm),),
            "configured_expansion_nm": ("NOT_EXPLICIT" if value is None else str(value),),
            "effective_expansion_nm": (str(source.effective_nm),),
        },
    )


@dataclass(frozen=True, slots=True)
class MaskExpansionCandidate(Candidate):
    source_evidence: MaskExpansionEvidence

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_mask_expansion(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Mask expansion fields must match their source-bound projection")
