"""Compare saved zone island removal modes with reviewed requirements."""

from pathlib import Path

from .design_lint_pcb_zone_island_area_evidence import (
    RULE_ID,
    ZoneIslandAreaCandidate,
    ZoneIslandAreaEvidence,
    project_zone_island_area,
)
from .design_lint_policy_models import DesignLintPolicy
from .pcb_drc_board_settings import source_bound_pcb_board_settings
from .pcb_zone_island_area_source import configured_zone_island_areas
from .project_models import ProjectConfig, ProjectKind
from .source_state_models import SourceHashInventory


def zone_island_area_candidates(
    root: Path, config: ProjectConfig, policy: DesignLintPolicy, hashes: SourceHashInventory
) -> tuple[ZoneIslandAreaCandidate, ...]:
    requirements = policy.pcb_zone_island_area_map
    if requirements is None or config.kind not in {ProjectKind.PCB, ProjectKind.PCB_ONLY}:
        return ()
    if config.kicad_version not in {"10.0.0", "10.0.5"}:
        raise ValueError(f"Zone requirements do not support KiCad {config.kicad_version}")
    source = source_bound_pcb_board_settings(root, config, hashes)
    if source is None:
        raise ValueError("Zone island removal requirements need a hashed PCB source")
    areas = configured_zone_island_areas(source.document)
    candidates: list[ZoneIslandAreaCandidate] = []
    for requirement in sorted(
        requirements.requirements, key=lambda item: item.zone_uuid.casefold()
    ):
        area = areas.get(requirement.zone_uuid.casefold())
        if area is None:
            raise ValueError(
                f"Zone {requirement.zone_uuid} lacks explicit area-based island removal settings"
            )
        if area >= requirement.minimum_area_nm2:
            continue
        evidence = ZoneIslandAreaEvidence(source, requirement, area)
        projection = project_zone_island_area(evidence)
        candidates.append(
            ZoneIslandAreaCandidate(
                rule_id=RULE_ID,
                subject=f"{source.board_path}#zone/{requirement.zone_uuid}",
                message=(
                    f"Saved zone island area {area} nm² is below the reviewed "
                    f"minimum {requirement.minimum_area_nm2} nm². Filled copper remains unverified."
                ),
                evidence=projection.evidence,
                source_evidence=evidence,
            )
        )
    return tuple(candidates)
