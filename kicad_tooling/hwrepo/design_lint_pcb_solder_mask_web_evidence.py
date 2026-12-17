"""Typed board evidence for the authored solder-mask web minimum."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .evidence import digest_bytes
from .pcb_drc_board_settings import (
    SourceBoundPcbBoardSettings,
    configured_minimum_solder_mask_sliver_nm,
)
from .pcb_drc_effective_minimum import effective_drc_minimum_nm
from .pcb_solder_mask_web_minimum_models import PcbSolderMaskWebMinimumMap

RULE_ID: Literal["pcb.solder_mask_web_minimum_underconfigured"] = (
    "pcb.solder_mask_web_minimum_underconfigured"
)
SETTING_PATH = "setup/solder_mask_min_width"
DEFAULT_MINIMUM_NM = {"10.0.0": 0, "10.0.5": 0}


@dataclass(frozen=True, slots=True)
class SolderMaskWebMinimumEvidence:
    source: SourceBoundPcbBoardSettings
    requirement: PcbSolderMaskWebMinimumMap

    @property
    def configured_nm(self) -> int | None:
        return configured_minimum_solder_mask_sliver_nm(self.source.document)

    @property
    def effective_nm(self) -> int:
        return effective_drc_minimum_nm(
            self.configured_nm, self.source.kicad_version, DEFAULT_MINIMUM_NM
        )

    def __post_init__(self) -> None:
        if self.source.kicad_version not in DEFAULT_MINIMUM_NM:
            raise ValueError("Solder-mask evidence requires a reviewed KiCad version")
        if self.effective_nm >= self.requirement.minimum_solder_mask_web_width_nm:
            raise ValueError("Solder-mask evidence requires an underconfigured floor")


def project_solder_mask_web_minimum(
    source: SolderMaskWebMinimumEvidence,
) -> CandidateEvidenceProjection:
    configured = source.configured_nm
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "source_path": (source.source.board_path,),
            "source_sha256": (source.source.source_sha256,),
            "kicad_version": (source.source.kicad_version,),
            "setting_path": (SETTING_PATH,),
            "requirement_map_sha256": (
                digest_bytes(source.requirement.model_dump_json().encode("utf-8")),
            ),
            "requirement_basis": (source.requirement.basis,),
            "required_minimum_solder_mask_web_width_nm": (
                str(source.requirement.minimum_solder_mask_web_width_nm),
            ),
            "configured_minimum_solder_mask_sliver_nm": (
                "NOT_EXPLICIT" if configured is None else str(configured),
            ),
            "effective_minimum_solder_mask_sliver_nm": (str(source.effective_nm),),
        },
    )


@dataclass(frozen=True, slots=True)
class SolderMaskWebMinimumCandidate(Candidate):
    source_evidence: SolderMaskWebMinimumEvidence

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_solder_mask_web_minimum(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Solder-mask fields must match their source-bound projection")
