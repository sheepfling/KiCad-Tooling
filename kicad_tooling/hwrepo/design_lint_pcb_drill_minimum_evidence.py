"""Typed project evidence for the plated-hole drill minimum."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .evidence import digest_bytes
from .pcb_drc_project_settings import (
    SourceBoundPcbDrcProjectSettings,
    configured_minimum_plated_hole_drill_nm,
)
from .pcb_drill_minimum_models import PcbDrillMinimumMap

RULE_ID: Literal["pcb.plated_hole_drill_minimum_underconfigured"] = (
    "pcb.plated_hole_drill_minimum_underconfigured"
)
SETTING_PATH = "board/design_settings/rules/min_through_hole_diameter"


@dataclass(frozen=True, slots=True)
class DrillMinimumEvidence:
    source: SourceBoundPcbDrcProjectSettings
    requirement: PcbDrillMinimumMap

    @property
    def configured_nm(self) -> int | None:
        return configured_minimum_plated_hole_drill_nm(self.source.document)

    def __post_init__(self) -> None:
        if self.source.kicad_version not in {"10.0.0", "10.0.5"}:
            raise ValueError("Plated-hole drill evidence requires a reviewed KiCad version")
        configured = self.configured_nm
        if configured is not None and configured >= self.requirement.minimum_plated_hole_drill_nm:
            raise ValueError("Plated-hole drill evidence requires an underconfigured floor")


def project_drill_minimum(
    source: DrillMinimumEvidence,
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
            "required_minimum_drill_nm": (str(source.requirement.minimum_plated_hole_drill_nm),),
            "configured_minimum_drill_nm": (
                "NOT_EXPLICIT" if configured is None else str(configured),
            ),
        },
    )


@dataclass(frozen=True, slots=True)
class DrillMinimumCandidate(Candidate):
    source_evidence: DrillMinimumEvidence

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_drill_minimum(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Plated-hole drill fields must match their source-bound projection")
