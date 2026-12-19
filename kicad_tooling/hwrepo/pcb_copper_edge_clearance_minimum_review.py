"""Compare authored copper-to-edge clearance minima with KiCad DRC settings."""

from __future__ import annotations

from pathlib import Path

from .design_lint_pcb_copper_edge_minimum_evidence import (
    DEFAULT_MINIMUM_NM,
    SETTING_PATH,
    CopperEdgeMinimumCandidate,
    CopperEdgeMinimumEvidence,
    project_copper_edge_minimum,
)
from .design_lint_pcb_copper_edge_minimum_evidence import (
    RULE_ID as _RULE_ID,
)
from .design_lint_policy_models import DesignLintPolicy
from .pcb_drc_project_settings import (
    configured_minimum_copper_edge_clearance_nm,
    source_bound_pcb_drc_project_settings,
)
from .project_models import ProjectConfig, ProjectKind
from .source_state_models import SourceHashInventory

RULE_ID = _RULE_ID
SUPPORTED_KICAD_VERSIONS = frozenset(DEFAULT_MINIMUM_NM)


def copper_edge_clearance_minimum_candidates(
    root: Path,
    config: ProjectConfig,
    policy: DesignLintPolicy,
    source_hashes: SourceHashInventory,
) -> tuple[CopperEdgeMinimumCandidate, ...]:
    """Review the board-edge clearance floor only when a project authors it."""
    requirement_map = policy.pcb_copper_edge_clearance_minimum_map
    if requirement_map is None or config.kind not in {ProjectKind.PCB, ProjectKind.PCB_ONLY}:
        return ()
    if config.kicad_version not in SUPPORTED_KICAD_VERSIONS:
        raise ValueError(f"Project requirements do not support KiCad {config.kicad_version}")
    source = source_bound_pcb_drc_project_settings(root, config, source_hashes)
    if source is None:
        raise ValueError("Project-authored copper-to-edge minimum requires KiCad settings")
    try:
        configured_minimum_nm = configured_minimum_copper_edge_clearance_nm(source.document)
    except (ValueError, TypeError) as exc:
        raise ValueError(
            f"{source.project_path}: could not read KiCad minimum copper-to-edge clearance: {exc}"
        ) from exc
    effective_minimum_nm = (
        DEFAULT_MINIMUM_NM[config.kicad_version]
        if configured_minimum_nm is None
        else configured_minimum_nm
    )
    required_nm = requirement_map.minimum_copper_edge_clearance_nm
    if effective_minimum_nm >= required_nm:
        return ()
    source_evidence = CopperEdgeMinimumEvidence(source, requirement_map)
    projection = project_copper_edge_minimum(source_evidence)
    setting = (
        f"KiCad {config.kicad_version}'s effective default"
        if configured_minimum_nm is None
        else "KiCad's configured minimum"
    )
    return (
        CopperEdgeMinimumCandidate(
            rule_id=projection.rule_id,
            subject=f"{source.project_path}#{SETTING_PATH}",
            message=(
                f"{setting} copper-to-edge clearance ({effective_minimum_nm} nm) "
                f"is below the project-authored fabrication minimum ({required_nm} nm); "
                "native DRC may allow copper closer to the board edge than the reviewed limit."
            ),
            evidence=projection.evidence,
            source_evidence=source_evidence,
        ),
    )
