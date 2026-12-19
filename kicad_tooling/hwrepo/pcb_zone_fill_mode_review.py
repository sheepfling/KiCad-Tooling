"""Compare saved zone fill mode modes with reviewed requirements."""

from pathlib import Path

from .design_lint_pcb_zone_fill_mode_evidence import (
    RULE_ID,
    ZoneFillModeCandidate,
    ZoneFillModeEvidence,
    project_zone_fill_mode,
)
from .design_lint_policy_models import DesignLintPolicy
from .pcb_drc_board_settings import source_bound_pcb_board_settings
from .pcb_zone_fill_mode_source import configured_zone_fill_modes
from .project_models import ProjectConfig, ProjectKind
from .source_state_models import SourceHashInventory


def zone_fill_mode_candidates(
    root: Path, config: ProjectConfig, policy: DesignLintPolicy, hashes: SourceHashInventory
) -> tuple[ZoneFillModeCandidate, ...]:
    requirements = policy.pcb_zone_fill_mode_map
    if requirements is None or config.kind not in {ProjectKind.PCB, ProjectKind.PCB_ONLY}:
        return ()
    if config.kicad_version not in {"10.0.0", "10.0.5"}:
        raise ValueError(f"Zone requirements do not support KiCad {config.kicad_version}")
    source = source_bound_pcb_board_settings(root, config, hashes)
    if source is None:
        raise ValueError("Zone fill mode requirements need a hashed PCB source")
    modes = configured_zone_fill_modes(source.document)
    candidates: list[ZoneFillModeCandidate] = []
    for requirement in sorted(
        requirements.requirements, key=lambda item: item.zone_uuid.casefold()
    ):
        mode = modes.get(requirement.zone_uuid.casefold())
        if mode is None:
            raise ValueError(f"Zone {requirement.zone_uuid} lacks fill settings")
        if mode == requirement.mode:
            continue
        evidence = ZoneFillModeEvidence(source, requirement, mode)
        projection = project_zone_fill_mode(evidence)
        candidates.append(
            ZoneFillModeCandidate(
                rule_id=RULE_ID,
                subject=f"{source.board_path}#zone/{requirement.zone_uuid}",
                message=(
                    f"Saved zone fill mode {mode} differs from reviewed "
                    f"{requirement.mode}. Filled copper remains unverified."
                ),
                evidence=projection.evidence,
                source_evidence=evidence,
            )
        )
    return tuple(candidates)
