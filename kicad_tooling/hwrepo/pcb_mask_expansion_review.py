"""Review source-bound board-level solder-mask expansion."""

from pathlib import Path

from .design_lint_pcb_mask_expansion_evidence import (
    DEFAULTS,
    RULE_ID,
    MaskExpansionCandidate,
    MaskExpansionEvidence,
    project_mask_expansion,
)
from .design_lint_policy_models import DesignLintPolicy
from .pcb_drc_board_settings import source_bound_pcb_board_settings
from .pcb_mask_expansion_source import configured_mask_expansion_nm, mask_expansion_overrides
from .project_models import ProjectConfig, ProjectKind
from .source_state_models import SourceHashInventory


def mask_expansion_candidates(
    root: Path, config: ProjectConfig, policy: DesignLintPolicy, source_hashes: SourceHashInventory
) -> tuple[MaskExpansionCandidate, ...]:
    """Compare the reviewed range with the effective board setting."""
    requirement = policy.pcb_mask_expansion_map
    if requirement is None or config.kind not in {ProjectKind.PCB, ProjectKind.PCB_ONLY}:
        return ()
    if config.kicad_version not in DEFAULTS:
        raise ValueError(f"Project requirements do not support KiCad {config.kicad_version}")
    source = source_bound_pcb_board_settings(root, config, source_hashes)
    if source is None:
        raise ValueError("Mask expansion requires a hashed PCB source")
    configured = configured_mask_expansion_nm(source.document)
    effective = DEFAULTS[config.kicad_version] if configured is None else configured
    scopes: list[tuple[str | None, int]] = [(None, effective)]
    scopes.extend(
        (endpoint, value) for endpoint, value, _ in mask_expansion_overrides(source.document)
    )
    candidates: list[MaskExpansionCandidate] = []
    for endpoint, value in scopes:
        if requirement.accepts(value):
            continue
        evidence = MaskExpansionEvidence(source, requirement, endpoint)
        subject = (
            f"{source.board_path}#setup/pad_to_mask_clearance"
            if endpoint is None
            else f"{source.board_path}#pad:{endpoint}"
        )
        candidates.append(
            MaskExpansionCandidate(
                rule_id=RULE_ID,
                subject=subject,
                message=(
                    f"Solder-mask expansion {value} nm is outside the reviewed range "
                    f"{requirement.minimum_expansion_nm}–{requirement.maximum_expansion_nm} nm. "
                    "Review the board setting and any footprint or pad overrides."
                ),
                evidence=project_mask_expansion(evidence).evidence,
                source_evidence=evidence,
            )
        )
    return tuple(candidates)
