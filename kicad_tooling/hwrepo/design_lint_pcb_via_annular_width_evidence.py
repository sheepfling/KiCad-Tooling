"""Typed project evidence for the via annular width minimum."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .evidence import digest_bytes
from .pcb_drc_project_settings import (
    SourceBoundPcbDrcProjectSettings,
    configured_minimum_via_annular_width_nm,
)
from .pcb_via_annular_width_models import PcbViaAnnularWidthMap

RULE_ID: Literal["pcb.via_annular_width_minimum_underconfigured"] = (
    "pcb.via_annular_width_minimum_underconfigured"
)
SETTING_PATH = "board/design_settings/rules/min_via_annular_width"


@dataclass(frozen=True, slots=True)
class ViaAnnularWidthMinimumEvidence:
    source: SourceBoundPcbDrcProjectSettings
    requirement: PcbViaAnnularWidthMap

    @property
    def configured_nm(self) -> int | None:
        return configured_minimum_via_annular_width_nm(self.source.document)

    def __post_init__(self) -> None:
        if self.source.kicad_version not in {"10.0.0", "10.0.5"}:
            raise ValueError("Via annular-width evidence requires a reviewed KiCad version")
        configured = self.configured_nm
        if configured is not None and configured >= self.requirement.minimum_via_annular_width_nm:
            raise ValueError("Via annular-width evidence requires an underconfigured floor")


def project_via_annular_width_minimum(
    source: ViaAnnularWidthMinimumEvidence,
) -> CandidateEvidenceProjection:
    configured = source.configured_nm
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "source_path": (source.source.project_path,),
            "source_sha256": (source.source.source_sha256,),
            "kicad_version": (source.source.kicad_version,),
            "setting_path": (SETTING_PATH,),
            "requirement_map_sha256": (
                digest_bytes(source.requirement.model_dump_json().encode("utf-8")),
            ),
            "requirement_basis": (source.requirement.basis,),
            "required_minimum_via_annular_width_nm": (
                str(source.requirement.minimum_via_annular_width_nm),
            ),
            "configured_minimum_via_annular_width_nm": (
                "NOT_EXPLICIT" if configured is None else str(configured),
            ),
        },
    )


@dataclass(frozen=True, slots=True)
class ViaAnnularWidthMinimumCandidate(Candidate):
    source_evidence: ViaAnnularWidthMinimumEvidence

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_via_annular_width_minimum(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Via annular-width fields must match their source-bound projection")
