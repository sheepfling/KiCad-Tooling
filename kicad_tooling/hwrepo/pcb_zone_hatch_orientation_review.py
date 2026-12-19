"""Compare reviewed per-zone hatch orientations with saved board settings."""

from pathlib import Path

from .design_lint_pcb_zone_hatch_orientation_evidence import (
    RULE_ID,
    ZoneHatchOrientationCandidate,
    ZoneHatchOrientationEvidence,
    project_zone_hatch_orientation,
)
from .design_lint_policy_models import DesignLintPolicy
from .pcb_drc_board_settings import source_bound_pcb_board_settings
from .pcb_zone_hatch_orientation_source import configured_zone_hatch_orientations
from .project_models import ProjectConfig, ProjectKind
from .source_state_models import SourceHashInventory


def zone_hatch_orientation_candidates(
    root: Path, config: ProjectConfig, policy: DesignLintPolicy, hashes: SourceHashInventory
) -> tuple[ZoneHatchOrientationCandidate, ...]:
    """Review explicit settings for each authored zone; missing evidence blocks the scan."""
    requirements = policy.pcb_zone_hatch_orientation_map
    if requirements is None or config.kind not in {ProjectKind.PCB, ProjectKind.PCB_ONLY}:
        return ()
    if config.kicad_version not in {"10.0.0", "10.0.5"}:
        raise ValueError(f"Zone requirements do not support KiCad {config.kicad_version}")
    source = source_bound_pcb_board_settings(root, config, hashes)
    if source is None:
        raise ValueError("Zone hatch orientation requirements need a hashed PCB source")
    orientations = configured_zone_hatch_orientations(source.document)
    candidates: list[ZoneHatchOrientationCandidate] = []
    for requirement in sorted(
        requirements.requirements, key=lambda item: item.zone_uuid.casefold()
    ):
        orientation = orientations.get(requirement.zone_uuid.casefold())
        if orientation is None:
            raise ValueError(f"Zone {requirement.zone_uuid} lacks an explicit hatch orientation")
        if orientation == requirement.orientation_udeg:
            continue
        evidence = ZoneHatchOrientationEvidence(source, requirement, orientation)
        projection = project_zone_hatch_orientation(evidence)
        candidates.append(
            ZoneHatchOrientationCandidate(
                rule_id=RULE_ID,
                subject=f"{source.board_path}#zone/{requirement.zone_uuid}",
                message=(
                    f"Saved zone hatch orientation {orientation} microdegrees differs from the reviewed "
                    f"orientation {requirement.orientation_udeg} microdegrees. Filled copper remains unverified."
                ),
                evidence=projection.evidence,
                source_evidence=evidence,
            )
        )
    return tuple(candidates)
