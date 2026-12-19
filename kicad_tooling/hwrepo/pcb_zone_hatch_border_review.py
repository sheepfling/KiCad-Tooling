"""Compare reviewed per-zone hatch border algorithms with saved board settings."""

from pathlib import Path

from .design_lint_pcb_zone_hatch_border_evidence import (
    RULE_ID,
    ZoneHatchBorderCandidate,
    ZoneHatchBorderEvidence,
    project_zone_hatch_border,
)
from .design_lint_policy_models import DesignLintPolicy
from .pcb_drc_board_settings import source_bound_pcb_board_settings
from .pcb_zone_hatch_border_source import configured_zone_hatch_borders
from .project_models import ProjectConfig, ProjectKind
from .source_state_models import SourceHashInventory


def zone_hatch_border_candidates(
    root: Path, config: ProjectConfig, policy: DesignLintPolicy, hashes: SourceHashInventory
) -> tuple[ZoneHatchBorderCandidate, ...]:
    """Review explicit settings for each authored zone; missing evidence blocks the scan."""
    requirements = policy.pcb_zone_hatch_border_map
    if requirements is None or config.kind not in {ProjectKind.PCB, ProjectKind.PCB_ONLY}:
        return ()
    if config.kicad_version not in {"10.0.0", "10.0.5"}:
        raise ValueError(f"Zone requirements do not support KiCad {config.kicad_version}")
    source = source_bound_pcb_board_settings(root, config, hashes)
    if source is None:
        raise ValueError("Zone hatch border algorithm requirements need a hashed PCB source")
    algorithms = configured_zone_hatch_borders(source.document)
    candidates: list[ZoneHatchBorderCandidate] = []
    for requirement in sorted(
        requirements.requirements, key=lambda item: item.zone_uuid.casefold()
    ):
        algorithm = algorithms.get(requirement.zone_uuid.casefold())
        if algorithm is None:
            raise ValueError(
                f"Zone {requirement.zone_uuid} lacks an explicit hatch border algorithm"
            )
        if algorithm == requirement.algorithm:
            continue
        evidence = ZoneHatchBorderEvidence(source, requirement, algorithm)
        projection = project_zone_hatch_border(evidence)
        candidates.append(
            ZoneHatchBorderCandidate(
                rule_id=RULE_ID,
                subject=f"{source.board_path}#zone/{requirement.zone_uuid}",
                message=(
                    f"Saved zone hatch border algorithm {algorithm} differs from the reviewed "
                    f"algorithm {requirement.algorithm}. Filled copper remains unverified."
                ),
                evidence=projection.evidence,
                source_evidence=evidence,
            )
        )
    return tuple(candidates)
