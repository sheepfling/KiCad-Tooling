"""Typed evidence for the project-authored copper-to-edge floor."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .evidence import digest_bytes
from .pcb_copper_edge_clearance_minimum_models import PcbCopperEdgeClearanceMinimumMap
from .pcb_drc_effective_minimum import effective_drc_minimum_nm
from .pcb_drc_project_settings import (
    SourceBoundPcbDrcProjectSettings,
    configured_minimum_copper_edge_clearance_nm,
)

CopperEdgeRuleId = Literal["pcb.copper_edge_clearance_minimum_underconfigured"]
RULE_ID: CopperEdgeRuleId = "pcb.copper_edge_clearance_minimum_underconfigured"
SETTING_PATH = "board/design_settings/rules/min_copper_edge_clearance"
DEFAULT_MINIMUM_NM = {"10.0.0": 500_000, "10.0.5": 500_000}


@dataclass(frozen=True, slots=True)
class CopperEdgeMinimumEvidence:
    """Retain the source and requirement used to evaluate the effective floor."""

    source: SourceBoundPcbDrcProjectSettings
    requirement: PcbCopperEdgeClearanceMinimumMap

    @property
    def configured_nm(self) -> int | None:
        return configured_minimum_copper_edge_clearance_nm(self.source.document)

    @property
    def effective_nm(self) -> int:
        return effective_drc_minimum_nm(
            self.configured_nm, self.source.kicad_version, DEFAULT_MINIMUM_NM
        )

    def __post_init__(self) -> None:
        if self.source.kicad_version not in DEFAULT_MINIMUM_NM:
            raise ValueError("Copper-edge evidence requires a reviewed KiCad version")
        if self.effective_nm >= self.requirement.minimum_copper_edge_clearance_nm:
            raise ValueError("Copper-edge evidence requires an underconfigured floor")


def project_copper_edge_minimum(source: CopperEdgeMinimumEvidence) -> CandidateEvidenceProjection:
    """Project the retained settings into stable report fields."""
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
            "required_minimum_copper_edge_clearance_nm": (
                str(source.requirement.minimum_copper_edge_clearance_nm),
            ),
            "configured_minimum_copper_edge_clearance_nm": (
                "NOT_EXPLICIT" if configured is None else str(configured),
            ),
            "effective_minimum_copper_edge_clearance_nm": (str(source.effective_nm),),
        },
    )


@dataclass(frozen=True, slots=True)
class CopperEdgeMinimumCandidate(Candidate):
    """Reject report fields that differ from the retained settings and requirement."""

    source_evidence: CopperEdgeMinimumEvidence

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_copper_edge_minimum(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Copper-edge fields must match their source-bound projection")
