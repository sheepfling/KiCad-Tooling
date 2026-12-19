"""Compare reviewed per-zone thermal bridge widths with saved board settings."""

from pathlib import Path

from .design_lint_pcb_zone_thermal_width_evidence import (
    RULE_ID,
    ZoneThermalWidthCandidate,
    ZoneThermalWidthEvidence,
    project_zone_thermal_width,
)
from .design_lint_policy_models import DesignLintPolicy
from .pcb_drc_board_settings import source_bound_pcb_board_settings
from .pcb_zone_thermal_width_source import configured_zone_thermal_widths
from .project_models import ProjectConfig, ProjectKind
from .source_state_models import SourceHashInventory


def zone_thermal_width_candidates(
    root: Path, config: ProjectConfig, policy: DesignLintPolicy, hashes: SourceHashInventory
) -> tuple[ZoneThermalWidthCandidate, ...]:
    """Review explicit settings for each authored zone; missing evidence blocks the scan."""
    requirements = policy.pcb_zone_thermal_width_map
    if requirements is None or config.kind not in {ProjectKind.PCB, ProjectKind.PCB_ONLY}:
        return ()
    if config.kicad_version not in {"10.0.0", "10.0.5"}:
        raise ValueError(f"Zone requirements do not support KiCad {config.kicad_version}")
    source = source_bound_pcb_board_settings(root, config, hashes)
    if source is None:
        raise ValueError("Zone thermal width requirements need a hashed PCB source")
    widths = configured_zone_thermal_widths(source.document)
    candidates: list[ZoneThermalWidthCandidate] = []
    for requirement in sorted(
        requirements.requirements, key=lambda item: item.zone_uuid.casefold()
    ):
        width = widths.get(requirement.zone_uuid.casefold())
        if width is None:
            raise ValueError(f"Zone {requirement.zone_uuid} lacks an explicit thermal bridge width")
        if width >= requirement.minimum_width_nm:
            continue
        evidence = ZoneThermalWidthEvidence(source, requirement, width)
        projection = project_zone_thermal_width(evidence)
        candidates.append(
            ZoneThermalWidthCandidate(
                rule_id=RULE_ID,
                subject=f"{source.board_path}#zone/{requirement.zone_uuid}",
                message=(
                    f"Saved zone thermal bridge width {width} nm is below the reviewed "
                    f"minimum {requirement.minimum_width_nm} nm. Actual filled copper remains unverified."
                ),
                evidence=projection.evidence,
                source_evidence=evidence,
            )
        )
    return tuple(candidates)
