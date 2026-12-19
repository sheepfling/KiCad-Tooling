"""Compare reviewed per-zone thermal gaps with saved board settings."""

from pathlib import Path

from .design_lint_pcb_zone_thermal_gap_evidence import (
    RULE_ID,
    ZoneThermalGapCandidate,
    ZoneThermalGapEvidence,
    project_zone_thermal_gap,
)
from .design_lint_policy_models import DesignLintPolicy
from .pcb_drc_board_settings import source_bound_pcb_board_settings
from .pcb_zone_thermal_gap_source import configured_zone_thermal_gaps
from .project_models import ProjectConfig, ProjectKind
from .source_state_models import SourceHashInventory


def zone_thermal_gap_candidates(
    root: Path, config: ProjectConfig, policy: DesignLintPolicy, hashes: SourceHashInventory
) -> tuple[ZoneThermalGapCandidate, ...]:
    """Review explicit settings for each authored zone; missing evidence blocks the scan."""
    requirements = policy.pcb_zone_thermal_gap_map
    if requirements is None or config.kind not in {ProjectKind.PCB, ProjectKind.PCB_ONLY}:
        return ()
    if config.kicad_version not in {"10.0.0", "10.0.5"}:
        raise ValueError(f"Zone requirements do not support KiCad {config.kicad_version}")
    source = source_bound_pcb_board_settings(root, config, hashes)
    if source is None:
        raise ValueError("Zone thermal gap requirements need a hashed PCB source")
    gaps = configured_zone_thermal_gaps(source.document)
    candidates: list[ZoneThermalGapCandidate] = []
    for requirement in sorted(
        requirements.requirements, key=lambda item: item.zone_uuid.casefold()
    ):
        gap = gaps.get(requirement.zone_uuid.casefold())
        if gap is None:
            raise ValueError(f"Zone {requirement.zone_uuid} lacks an explicit thermal gap")
        if gap >= requirement.minimum_gap_nm:
            continue
        evidence = ZoneThermalGapEvidence(source, requirement, gap)
        projection = project_zone_thermal_gap(evidence)
        candidates.append(
            ZoneThermalGapCandidate(
                rule_id=RULE_ID,
                subject=f"{source.board_path}#zone/{requirement.zone_uuid}",
                message=(
                    f"Saved zone thermal gap {gap} nm is below the reviewed "
                    f"minimum {requirement.minimum_gap_nm} nm. Actual filled copper remains unverified."
                ),
                evidence=projection.evidence,
                source_evidence=evidence,
            )
        )
    return tuple(candidates)
