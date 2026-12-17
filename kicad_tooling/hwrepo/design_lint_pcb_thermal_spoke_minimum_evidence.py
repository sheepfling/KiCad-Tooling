"""Source-bound evidence for an authored thermal relief spoke minimum."""

from dataclasses import dataclass
from typing import Literal

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .evidence import digest_bytes
from .pcb_drc_project_settings import (
    SourceBoundPcbDrcProjectSettings,
    configured_minimum_resolved_spokes,
)
from .pcb_thermal_spoke_minimum_models import PcbThermalSpokeMinimumMap

ThermalSpokeRuleId = Literal["pcb.thermal_spoke_minimum_underconfigured"]
RULE_ID: ThermalSpokeRuleId = "pcb.thermal_spoke_minimum_underconfigured"
SETTING_PATH = "board/design_settings/rules/min_resolved_spokes"
DEFAULT_SPOKES = {"10.0.0": 2, "10.0.5": 2}


@dataclass(frozen=True, slots=True)
class ThermalSpokeMinimumEvidence:
    source: SourceBoundPcbDrcProjectSettings
    requirement: PcbThermalSpokeMinimumMap

    @property
    def configured(self) -> int | None:
        return configured_minimum_resolved_spokes(self.source.document)

    @property
    def effective(self) -> int:
        return (
            DEFAULT_SPOKES[self.source.kicad_version]
            if self.configured is None
            else self.configured
        )

    def __post_init__(self) -> None:
        if self.source.kicad_version not in DEFAULT_SPOKES:
            raise ValueError("Thermal-spoke evidence requires a reviewed KiCad version")
        if self.effective >= self.requirement.minimum_resolved_spokes:
            raise ValueError("Thermal-spoke evidence requires an underconfigured count")


def project_thermal_spoke_minimum(
    source: ThermalSpokeMinimumEvidence,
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
            "required_minimum_resolved_spokes": (str(source.requirement.minimum_resolved_spokes),),
            "configured_minimum_resolved_spokes": (
                "NOT_EXPLICIT" if configured is None else str(configured),
            ),
            "effective_minimum_resolved_spokes": (str(source.effective),),
        },
    )


@dataclass(frozen=True, slots=True)
class ThermalSpokeMinimumCandidate(Candidate):
    source_evidence: ThermalSpokeMinimumEvidence

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_thermal_spoke_minimum(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Thermal-spoke fields must match their source-bound projection")
