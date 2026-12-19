"""Compare reviewed per-zone copper clearances with saved board settings."""

from pathlib import Path

from .design_lint_pcb_zone_clearance_evidence import (
    RULE_ID,
    ZoneClearanceCandidate,
    ZoneClearanceEvidence,
    project_zone_clearance,
)
from .design_lint_policy_models import DesignLintPolicy
from .pcb_drc_board_settings import source_bound_pcb_board_settings
from .pcb_zone_clearance_source import configured_zone_clearances
from .project_models import ProjectConfig, ProjectKind
from .source_state_models import SourceHashInventory


def zone_clearance_candidates(
    root: Path, config: ProjectConfig, policy: DesignLintPolicy, hashes: SourceHashInventory
) -> tuple[ZoneClearanceCandidate, ...]:
    """Review explicit settings for each authored zone; missing evidence blocks the scan."""
    requirements = policy.pcb_zone_clearance_map
    if requirements is None or config.kind not in {ProjectKind.PCB, ProjectKind.PCB_ONLY}:
        return ()
    if config.kicad_version not in {"10.0.0", "10.0.5"}:
        raise ValueError(f"Zone requirements do not support KiCad {config.kicad_version}")
    source = source_bound_pcb_board_settings(root, config, hashes)
    if source is None:
        raise ValueError("Zone copper clearance requirements need a hashed PCB source")
    clearances = configured_zone_clearances(source.document)
    candidates: list[ZoneClearanceCandidate] = []
    for requirement in sorted(
        requirements.requirements, key=lambda item: item.zone_uuid.casefold()
    ):
        clearance = clearances.get(requirement.zone_uuid.casefold())
        if clearance is None:
            raise ValueError(f"Zone {requirement.zone_uuid} lacks an explicit copper clearance")
        if clearance >= requirement.minimum_clearance_nm:
            continue
        evidence = ZoneClearanceEvidence(source, requirement, clearance)
        projection = project_zone_clearance(evidence)
        candidates.append(
            ZoneClearanceCandidate(
                rule_id=RULE_ID,
                subject=f"{source.board_path}#zone/{requirement.zone_uuid}",
                message=(
                    f"Saved zone copper clearance {clearance} nm is below the reviewed "
                    f"minimum {requirement.minimum_clearance_nm} nm. Actual filled copper remains unverified."
                ),
                evidence=projection.evidence,
                source_evidence=evidence,
            )
        )
    return tuple(candidates)
