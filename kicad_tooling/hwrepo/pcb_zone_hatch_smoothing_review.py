"""Compare reviewed per-zone hatch smoothing levels with saved board settings."""

from pathlib import Path

from .design_lint_pcb_zone_hatch_smoothing_evidence import (
    RULE_ID,
    ZoneHatchSmoothingCandidate,
    ZoneHatchSmoothingEvidence,
    project_zone_hatch_smoothing,
)
from .design_lint_policy_models import DesignLintPolicy
from .pcb_drc_board_settings import source_bound_pcb_board_settings
from .pcb_zone_hatch_smoothing_source import configured_zone_hatch_smoothing_levels
from .project_models import ProjectConfig, ProjectKind
from .source_state_models import SourceHashInventory


def zone_hatch_smoothing_candidates(
    root: Path, config: ProjectConfig, policy: DesignLintPolicy, hashes: SourceHashInventory
) -> tuple[ZoneHatchSmoothingCandidate, ...]:
    """Review explicit settings for each authored zone; missing evidence blocks the scan."""
    requirements = policy.pcb_zone_hatch_smoothing_map
    if requirements is None or config.kind not in {ProjectKind.PCB, ProjectKind.PCB_ONLY}:
        return ()
    if config.kicad_version not in {"10.0.0", "10.0.5"}:
        raise ValueError(f"Zone requirements do not support KiCad {config.kicad_version}")
    source = source_bound_pcb_board_settings(root, config, hashes)
    if source is None:
        raise ValueError("Zone hatch smoothing level requirements need a hashed PCB source")
    levels = configured_zone_hatch_smoothing_levels(source.document)
    candidates: list[ZoneHatchSmoothingCandidate] = []
    for requirement in sorted(
        requirements.requirements, key=lambda item: item.zone_uuid.casefold()
    ):
        level = levels.get(requirement.zone_uuid.casefold())
        if level is None:
            raise ValueError(
                f"Zone {requirement.zone_uuid} lacks an explicit hatch smoothing level"
            )
        if level == requirement.level:
            continue
        evidence = ZoneHatchSmoothingEvidence(source, requirement, level)
        projection = project_zone_hatch_smoothing(evidence)
        candidates.append(
            ZoneHatchSmoothingCandidate(
                rule_id=RULE_ID,
                subject=f"{source.board_path}#zone/{requirement.zone_uuid}",
                message=(
                    f"Saved zone hatch smoothing level {level} differs from the reviewed "
                    f"level {requirement.level}. Filled copper remains unverified."
                ),
                evidence=projection.evidence,
                source_evidence=evidence,
            )
        )
    return tuple(candidates)
