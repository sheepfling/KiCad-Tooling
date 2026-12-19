"""Compare authored solder-mask web minima with source-bound KiCad board settings."""

from __future__ import annotations

from pathlib import Path

from .design_lint_pcb_solder_mask_web_evidence import (
    DEFAULT_MINIMUM_NM,
    SETTING_PATH,
    SolderMaskWebMinimumCandidate,
    SolderMaskWebMinimumEvidence,
    project_solder_mask_web_minimum,
)
from .design_lint_pcb_solder_mask_web_evidence import (
    RULE_ID as _RULE_ID,
)
from .design_lint_policy_models import DesignLintPolicy
from .pcb_drc_board_settings import (
    configured_minimum_solder_mask_sliver_nm,
    source_bound_pcb_board_settings,
)
from .project_models import ProjectConfig, ProjectKind
from .source_state_models import SourceHashInventory

RULE_ID = _RULE_ID
SUPPORTED_KICAD_VERSIONS = frozenset(DEFAULT_MINIMUM_NM)


def solder_mask_web_minimum_candidates(
    root: Path,
    config: ProjectConfig,
    policy: DesignLintPolicy,
    source_hashes: SourceHashInventory,
) -> tuple[SolderMaskWebMinimumCandidate, ...]:
    """Review the solder-mask sliver floor only when the project authors one."""
    requirement_map = policy.pcb_solder_mask_web_minimum_map
    if requirement_map is None or config.kind not in {ProjectKind.PCB, ProjectKind.PCB_ONLY}:
        return ()
    if config.kicad_version not in SUPPORTED_KICAD_VERSIONS:
        raise ValueError(f"Project requirements do not support KiCad {config.kicad_version}")
    source = source_bound_pcb_board_settings(root, config, source_hashes)
    if source is None:
        raise ValueError("Project-authored solder-mask web minimum requires a hashed PCB source")
    try:
        configured_minimum_nm = configured_minimum_solder_mask_sliver_nm(source.document)
    except (ValueError, TypeError) as exc:
        raise ValueError(
            f"{source.board_path}: could not read KiCad minimum solder-mask sliver: {exc}"
        ) from exc
    effective_minimum_nm = (
        DEFAULT_MINIMUM_NM[config.kicad_version]
        if configured_minimum_nm is None
        else configured_minimum_nm
    )
    if effective_minimum_nm >= requirement_map.minimum_solder_mask_web_width_nm:
        return ()
    evidence = SolderMaskWebMinimumEvidence(source, requirement_map)
    projection = project_solder_mask_web_minimum(evidence)
    required_nm = requirement_map.minimum_solder_mask_web_width_nm
    setting = (
        f"KiCad {config.kicad_version}'s effective default solder-mask sliver minimum"
        if configured_minimum_nm is None
        else "KiCad's configured minimum solder-mask sliver"
    )
    return (
        SolderMaskWebMinimumCandidate(
            rule_id=projection.rule_id,
            subject=f"{source.board_path}#{SETTING_PATH}",
            message=(
                f"{setting} ({effective_minimum_nm} nm) is below the project-authored "
                f"fabrication minimum ({required_nm} nm); native DRC may allow "
                "solder-mask webs narrower than the reviewed limit."
            ),
            evidence=projection.evidence,
            source_evidence=evidence,
        ),
    )
