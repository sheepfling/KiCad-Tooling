"""Compare authored silkscreen text-thickness minima with source-bound KiCad settings."""

from __future__ import annotations

from pathlib import Path

from .design_lint_pcb_silkscreen_text_thickness_evidence import (
    RULE_ID as _RULE_ID,
)
from .design_lint_pcb_silkscreen_text_thickness_evidence import (
    SETTING_PATH,
    SilkscreenTextThicknessMinimumCandidate,
    SilkscreenTextThicknessMinimumEvidence,
    project_silkscreen_text_thickness_minimum,
)
from .design_lint_policy_models import DesignLintPolicy
from .pcb_drc_project_settings import (
    configured_minimum_text_thickness_nm,
    source_bound_pcb_drc_project_settings,
)
from .project_models import ProjectConfig, ProjectKind
from .source_state_models import SourceHashInventory

RULE_ID = _RULE_ID
SUPPORTED_KICAD_VERSIONS = frozenset({"10.0.0", "10.0.5"})


def silkscreen_text_thickness_minimum_candidates(
    root: Path,
    config: ProjectConfig,
    policy: DesignLintPolicy,
    source_hashes: SourceHashInventory,
) -> tuple[SilkscreenTextThicknessMinimumCandidate, ...]:
    """Review explicit authored minimums against the current KiCad project source."""
    requirement_map = policy.pcb_silkscreen_text_thickness_minimum_map
    if requirement_map is None or config.kind not in {ProjectKind.PCB, ProjectKind.PCB_ONLY}:
        return ()
    if config.kicad_version not in SUPPORTED_KICAD_VERSIONS:
        raise ValueError(f"Project requirements do not support KiCad {config.kicad_version}")
    source = source_bound_pcb_drc_project_settings(root, config, source_hashes)
    if source is None:
        raise ValueError(
            "Project-authored silkscreen text-thickness minimum requires hashed KiCad settings"
        )
    try:
        configured_minimum_nm = configured_minimum_text_thickness_nm(source.document)
    except (ValueError, TypeError) as exc:
        raise ValueError(
            f"{source.project_path}: could not read KiCad minimum silkscreen text thickness: {exc}"
        ) from exc
    if (
        configured_minimum_nm is not None
        and configured_minimum_nm >= requirement_map.minimum_silkscreen_text_thickness_nm
    ):
        return ()
    evidence = SilkscreenTextThicknessMinimumEvidence(source, requirement_map)
    projection = project_silkscreen_text_thickness_minimum(evidence)
    required_nm = requirement_map.minimum_silkscreen_text_thickness_nm
    if configured_minimum_nm is None:
        message = (
            "KiCad's minimum silkscreen text thickness is not explicitly configured, so the "
            f"project-authored minimum ({required_nm} nm) cannot be verified."
        )
    else:
        message = (
            f"KiCad's configured minimum silkscreen text thickness ({configured_minimum_nm} nm) is "
            f"below the project-authored minimum ({required_nm} nm)."
        )
    return (
        SilkscreenTextThicknessMinimumCandidate(
            rule_id=projection.rule_id,
            subject=f"{source.project_path}#{SETTING_PATH}",
            message=message,
            evidence=projection.evidence,
            source_evidence=evidence,
        ),
    )
