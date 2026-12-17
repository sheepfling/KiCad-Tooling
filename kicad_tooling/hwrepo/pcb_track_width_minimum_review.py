"""Compare authored board-wide track-width minima with KiCad DRC settings."""

from __future__ import annotations

from pathlib import Path

from .design_lint_pcb_track_width_minimum_evidence import (
    RULE_ID as _RULE_ID,
)
from .design_lint_pcb_track_width_minimum_evidence import (
    SETTING_PATH,
    TrackWidthMinimumCandidate,
    TrackWidthMinimumEvidence,
    project_track_width_minimum,
)
from .design_lint_policy_models import DesignLintPolicy
from .pcb_drc_project_settings import (
    configured_minimum_track_width_nm,
    source_bound_pcb_drc_project_settings,
)
from .project_models import ProjectConfig, ProjectKind
from .source_state_models import SourceHashInventory

RULE_ID = _RULE_ID
SUPPORTED_KICAD_VERSIONS = frozenset({"10.0.0", "10.0.5"})


def track_width_minimum_candidates(
    root: Path,
    config: ProjectConfig,
    policy: DesignLintPolicy,
    source_hashes: SourceHashInventory,
) -> tuple[TrackWidthMinimumCandidate, ...]:
    """Review the track-width DRC floor only when the project authors a minimum."""
    requirement_map = policy.pcb_track_width_minimum_map
    if requirement_map is None or config.kind not in {ProjectKind.PCB, ProjectKind.PCB_ONLY}:
        return ()
    if config.kicad_version not in SUPPORTED_KICAD_VERSIONS:
        raise ValueError(f"Project requirements do not support KiCad {config.kicad_version}")
    source = source_bound_pcb_drc_project_settings(root, config, source_hashes)
    if source is None:
        raise ValueError("Project-authored track-width minimum requires KiCad settings")
    try:
        configured_minimum_nm = configured_minimum_track_width_nm(source.document)
    except (ValueError, TypeError) as exc:
        raise ValueError(
            f"{source.project_path}: could not read KiCad track-width minimum: {exc}"
        ) from exc
    if (
        configured_minimum_nm is not None
        and configured_minimum_nm >= requirement_map.minimum_track_width_nm
    ):
        return ()
    evidence = TrackWidthMinimumEvidence(source, requirement_map)
    projection = project_track_width_minimum(evidence)
    required_nm = requirement_map.minimum_track_width_nm
    if configured_minimum_nm is None:
        message = (
            "The project-authored minimum track width is not explicitly present in KiCad DRC "
            "settings; review the effective rule before relying on native track-width checks."
        )
    else:
        message = (
            f"KiCad's configured minimum track width ({configured_minimum_nm} nm) is below "
            f"the project-authored fabrication minimum ({required_nm} nm); native DRC may "
            "allow tracks below the reviewed fabrication limit."
        )
    return (
        TrackWidthMinimumCandidate(
            rule_id=projection.rule_id,
            subject=f"{source.project_path}#{SETTING_PATH}",
            message=message,
            evidence=projection.evidence,
            source_evidence=evidence,
        ),
    )
