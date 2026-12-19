"""Typed project evidence for the microvia diameter minimum."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .evidence import digest_bytes
from .pcb_drc_project_settings import (
    SourceBoundPcbDrcProjectSettings,
    configured_minimum_microvia_diameter_nm,
)
from .pcb_microvia_diameter_minimum_models import PcbMicroviaDiameterMinimumMap

RULE_ID: Literal["pcb.microvia_diameter_minimum_underconfigured"] = (
    "pcb.microvia_diameter_minimum_underconfigured"
)
SETTING_PATH = "board/design_settings/rules/min_microvia_diameter"


@dataclass(frozen=True, slots=True)
class MicroviaDiameterMinimumEvidence:
    source: SourceBoundPcbDrcProjectSettings
    requirement: PcbMicroviaDiameterMinimumMap

    @property
    def configured_nm(self) -> int | None:
        return configured_minimum_microvia_diameter_nm(self.source.document)

    def __post_init__(self) -> None:
        if self.source.kicad_version not in {"10.0.0", "10.0.5"}:
            raise ValueError("Microvia diameter evidence requires a reviewed KiCad version")
        configured = self.configured_nm
        if configured is not None and configured >= self.requirement.minimum_microvia_diameter_nm:
            raise ValueError("Microvia diameter evidence requires an underconfigured floor")


def project_microvia_diameter_minimum(
    source: MicroviaDiameterMinimumEvidence,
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
            "required_minimum_diameter_nm": (str(source.requirement.minimum_microvia_diameter_nm),),
            "configured_minimum_diameter_nm": (
                "NOT_EXPLICIT" if configured is None else str(configured),
            ),
        },
    )


@dataclass(frozen=True, slots=True)
class MicroviaDiameterMinimumCandidate(Candidate):
    source_evidence: MicroviaDiameterMinimumEvidence

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_microvia_diameter_minimum(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Microvia diameter fields must match their source-bound projection")
