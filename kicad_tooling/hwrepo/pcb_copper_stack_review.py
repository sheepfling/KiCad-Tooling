"""Compare the saved board copper stack with the project-authored inventory."""

from pathlib import Path

from .design_lint_pcb_copper_stack_evidence import (
    RULE_ID,
    CopperStackCandidate,
    CopperStackEvidence,
    project_copper_stack,
)
from .design_lint_policy_models import DesignLintPolicy
from .pcb_copper_stack_source import configured_copper_stack
from .pcb_drc_board_settings import source_bound_pcb_board_settings
from .project_models import ProjectConfig, ProjectKind
from .source_state_models import SourceHashInventory


def copper_stack_candidates(
    root: Path, config: ProjectConfig, policy: DesignLintPolicy, source_hashes: SourceHashInventory
) -> tuple[CopperStackCandidate, ...]:
    """Review an explicit stack requirement on supported KiCad versions."""
    requirement = policy.pcb_copper_stack_map
    if requirement is None or config.kind not in {ProjectKind.PCB, ProjectKind.PCB_ONLY}:
        return ()
    if config.kicad_version not in {"10.0.0", "10.0.5"}:
        raise ValueError(f"Project requirements do not support KiCad {config.kicad_version}")
    source = source_bound_pcb_board_settings(root, config, source_hashes)
    if source is None:
        raise ValueError("Project-authored copper stack requires a hashed PCB source")
    observed = configured_copper_stack(source.document)
    if observed == requirement.copper_layers:
        return ()
    evidence = CopperStackEvidence(source, requirement)
    projection = project_copper_stack(evidence)
    return (
        CopperStackCandidate(
            rule_id=RULE_ID,
            subject=f"{source.board_path}#layers",
            message=f"Saved copper stack {observed} differs from the reviewed stack {requirement.copper_layers}.",
            evidence=projection.evidence,
            source_evidence=evidence,
        ),
    )
