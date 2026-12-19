"""Compare authored hole-to-hole clearance minima with source-bound KiCad settings."""

from __future__ import annotations

from pathlib import Path

from .design_lint_pcb_hole_to_hole_clearance_evidence import (
    RULE_ID as _RULE_ID,
)
from .design_lint_pcb_hole_to_hole_clearance_evidence import (
    SETTING_PATH,
    HoleToHoleClearanceMinimumCandidate,
    HoleToHoleClearanceMinimumEvidence,
    project_hole_to_hole_clearance_minimum,
)
from .design_lint_policy_models import DesignLintPolicy
from .pcb_drc_project_settings import (
    configured_minimum_hole_to_hole_clearance_nm,
    source_bound_pcb_drc_project_settings,
)
from .project_models import ProjectConfig, ProjectKind
from .source_state_models import SourceHashInventory

RULE_ID = _RULE_ID
SUPPORTED_KICAD_VERSIONS = frozenset({"10.0.0", "10.0.5"})


def hole_to_hole_clearance_minimum_candidates(
    root: Path,
    config: ProjectConfig,
    policy: DesignLintPolicy,
    source_hashes: SourceHashInventory,
) -> tuple[HoleToHoleClearanceMinimumCandidate, ...]:
    """Review explicit authored minimums against the current KiCad project source."""
    requirement_map = policy.pcb_hole_to_hole_clearance_minimum_map
    if requirement_map is None or config.kind not in {ProjectKind.PCB, ProjectKind.PCB_ONLY}:
        return ()
    if config.kicad_version not in SUPPORTED_KICAD_VERSIONS:
        raise ValueError(f"Project requirements do not support KiCad {config.kicad_version}")
    source = source_bound_pcb_drc_project_settings(root, config, source_hashes)
    if source is None:
        raise ValueError(
            "Project-authored hole-to-hole clearance minimum requires hashed KiCad settings"
        )
    try:
        configured_minimum_nm = configured_minimum_hole_to_hole_clearance_nm(source.document)
    except (ValueError, TypeError) as exc:
        raise ValueError(
            f"{source.project_path}: could not read KiCad minimum hole-to-hole clearance: {exc}"
        ) from exc
    if (
        configured_minimum_nm is not None
        and configured_minimum_nm >= requirement_map.minimum_hole_to_hole_clearance_nm
    ):
        return ()
    evidence = HoleToHoleClearanceMinimumEvidence(source, requirement_map)
    projection = project_hole_to_hole_clearance_minimum(evidence)
    required_nm = requirement_map.minimum_hole_to_hole_clearance_nm
    if configured_minimum_nm is None:
        message = (
            f"The project-authored hole-to-hole clearance minimum ({required_nm} nm) is not "
            "explicitly configured in KiCad; its effective default is not assumed."
        )
    else:
        message = (
            f"KiCad's configured minimum hole-to-hole clearance ({configured_minimum_nm} nm) is "
            f"below the project-authored minimum ({required_nm} nm)."
        )
    return (
        HoleToHoleClearanceMinimumCandidate(
            rule_id=projection.rule_id,
            subject=f"{source.project_path}#{SETTING_PATH}",
            message=message,
            evidence=projection.evidence,
            source_evidence=evidence,
        ),
    )
