"""Compare reviewed per-zone hatch thicknesses with saved board settings."""

from pathlib import Path

from .design_lint_pcb_zone_hatch_thickness_evidence import (
    RULE_ID,
    ZoneHatchThicknessCandidate,
    ZoneHatchThicknessEvidence,
    project_zone_hatch_thickness,
)
from .design_lint_policy_models import DesignLintPolicy
from .pcb_drc_board_settings import source_bound_pcb_board_settings
from .pcb_zone_hatch_thickness_source import configured_zone_hatch_thicknesses
from .project_models import ProjectConfig, ProjectKind
from .source_state_models import SourceHashInventory


def zone_hatch_thickness_candidates(
    root: Path, config: ProjectConfig, policy: DesignLintPolicy, hashes: SourceHashInventory
) -> tuple[ZoneHatchThicknessCandidate, ...]:
    """Review explicit settings for each authored zone; missing evidence blocks the scan."""
    requirements = policy.pcb_zone_hatch_thickness_map
    if requirements is None or config.kind not in {ProjectKind.PCB, ProjectKind.PCB_ONLY}:
        return ()
    if config.kicad_version not in {"10.0.0", "10.0.5"}:
        raise ValueError(f"Zone requirements do not support KiCad {config.kicad_version}")
    source = source_bound_pcb_board_settings(root, config, hashes)
    if source is None:
        raise ValueError("Zone hatch thickness requirements need a hashed PCB source")
    thicknesses = configured_zone_hatch_thicknesses(source.document)
    candidates: list[ZoneHatchThicknessCandidate] = []
    for requirement in sorted(
        requirements.requirements, key=lambda item: item.zone_uuid.casefold()
    ):
        thickness = thicknesses.get(requirement.zone_uuid.casefold())
        if thickness is None:
            raise ValueError(f"Zone {requirement.zone_uuid} lacks an explicit hatch thickness")
        if thickness >= requirement.minimum_thickness_nm:
            continue
        evidence = ZoneHatchThicknessEvidence(source, requirement, thickness)
        projection = project_zone_hatch_thickness(evidence)
        candidates.append(
            ZoneHatchThicknessCandidate(
                rule_id=RULE_ID,
                subject=f"{source.board_path}#zone/{requirement.zone_uuid}",
                message=(
                    f"Saved zone hatch thickness {thickness} nm is below the reviewed "
                    f"minimum {requirement.minimum_thickness_nm} nm. Actual filled copper remains unverified."
                ),
                evidence=projection.evidence,
                source_evidence=evidence,
            )
        )
    return tuple(candidates)
