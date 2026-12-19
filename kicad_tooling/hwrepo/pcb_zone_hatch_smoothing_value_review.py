"""Compare reviewed per-zone hatch smoothing values with saved board settings."""

from pathlib import Path

from .design_lint_pcb_zone_hatch_smoothing_value_evidence import (
    RULE_ID,
    ZoneHatchSmoothingValueCandidate,
    ZoneHatchSmoothingValueEvidence,
    project_zone_hatch_smoothing_value,
)
from .design_lint_policy_models import DesignLintPolicy
from .pcb_drc_board_settings import source_bound_pcb_board_settings
from .pcb_zone_hatch_smoothing_value_source import configured_zone_hatch_smoothing_values
from .project_models import ProjectConfig, ProjectKind
from .source_state_models import SourceHashInventory


def zone_hatch_smoothing_value_candidates(
    root: Path, config: ProjectConfig, policy: DesignLintPolicy, hashes: SourceHashInventory
) -> tuple[ZoneHatchSmoothingValueCandidate, ...]:
    """Review explicit settings for each authored zone; missing evidence blocks the scan."""
    requirements = policy.pcb_zone_hatch_smoothing_value_map
    if requirements is None or config.kind not in {ProjectKind.PCB, ProjectKind.PCB_ONLY}:
        return ()
    if config.kicad_version not in {"10.0.0", "10.0.5"}:
        raise ValueError(f"Zone requirements do not support KiCad {config.kicad_version}")
    source = source_bound_pcb_board_settings(root, config, hashes)
    if source is None:
        raise ValueError("Zone hatch smoothing value requirements need a hashed PCB source")
    levels = configured_zone_hatch_smoothing_values(source.document)
    candidates: list[ZoneHatchSmoothingValueCandidate] = []
    for requirement in sorted(
        requirements.requirements, key=lambda item: item.zone_uuid.casefold()
    ):
        value = levels.get(requirement.zone_uuid.casefold())
        if value is None:
            raise ValueError(
                f"Zone {requirement.zone_uuid} lacks an explicit hatch smoothing value"
            )
        if value == requirement.value_ppm:
            continue
        evidence = ZoneHatchSmoothingValueEvidence(source, requirement, value)
        projection = project_zone_hatch_smoothing_value(evidence)
        candidates.append(
            ZoneHatchSmoothingValueCandidate(
                rule_id=RULE_ID,
                subject=f"{source.board_path}#zone/{requirement.zone_uuid}",
                message=(
                    f"Saved zone hatch smoothing value {value} ppm differs from the reviewed "
                    f"value {requirement.value_ppm} ppm. Filled copper remains unverified."
                ),
                evidence=projection.evidence,
                source_evidence=evidence,
            )
        )
    return tuple(candidates)
