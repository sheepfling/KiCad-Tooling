"""Source-bound evidence for an authored copper connection width minimum."""

from dataclasses import dataclass
from typing import Literal

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .evidence import digest_bytes
from .pcb_connection_width_minimum_models import PcbConnectionWidthMinimumMap
from .pcb_drc_project_settings import (
    SourceBoundPcbDrcProjectSettings,
    configured_minimum_connection_width_nm,
)

ConnectionWidthRuleId = Literal["pcb.connection_width_minimum_underconfigured"]
RULE_ID: ConnectionWidthRuleId = "pcb.connection_width_minimum_underconfigured"
SETTING_PATH = "board/design_settings/rules/min_connection"
DEFAULT_WIDTH_NM = {"10.0.0": 0, "10.0.5": 0}


@dataclass(frozen=True, slots=True)
class ConnectionWidthMinimumEvidence:
    source: SourceBoundPcbDrcProjectSettings
    requirement: PcbConnectionWidthMinimumMap

    @property
    def configured(self) -> int | None:
        return configured_minimum_connection_width_nm(self.source.document)

    @property
    def effective(self) -> int:
        return (
            DEFAULT_WIDTH_NM[self.source.kicad_version]
            if self.configured is None
            else self.configured
        )

    def __post_init__(self) -> None:
        if self.source.kicad_version not in DEFAULT_WIDTH_NM:
            raise ValueError("Connection-width evidence requires a reviewed KiCad version")
        if self.effective >= self.requirement.minimum_connection_width_nm:
            raise ValueError("Connection-width evidence requires an underconfigured width")


def project_connection_width_minimum(
    source: ConnectionWidthMinimumEvidence,
) -> CandidateEvidenceProjection:
    configured = source.configured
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
            "required_minimum_connection_width_nm": (
                str(source.requirement.minimum_connection_width_nm),
            ),
            "configured_minimum_connection_width_nm": (
                "NOT_EXPLICIT" if configured is None else str(configured),
            ),
            "effective_minimum_connection_width_nm": (str(source.effective),),
        },
    )


@dataclass(frozen=True, slots=True)
class ConnectionWidthMinimumCandidate(Candidate):
    source_evidence: ConnectionWidthMinimumEvidence

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_connection_width_minimum(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Connection-width fields must match their source-bound projection")
