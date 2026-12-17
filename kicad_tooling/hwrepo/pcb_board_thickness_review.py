"""Compare a saved nominal PCB thickness with a project-authored range."""

from pathlib import Path

from .design_lint_pcb_board_thickness_evidence import (
    RULE_ID,
    BoardThicknessCandidate,
    BoardThicknessEvidence,
    project_board_thickness,
)
from .design_lint_policy_models import DesignLintPolicy
from .pcb_drc_board_settings import configured_board_thickness_nm, source_bound_pcb_board_settings
from .project_models import ProjectConfig, ProjectKind
from .source_state_models import SourceHashInventory


def board_thickness_candidates(
    root: Path, config: ProjectConfig, policy: DesignLintPolicy, source_hashes: SourceHashInventory
) -> tuple[BoardThicknessCandidate, ...]:
    """Review the saved nominal thickness against the authored range."""
    requirement = policy.pcb_board_thickness_map
    if requirement is None or config.kind is not ProjectKind.PCB:
        return ()
    if config.kicad_version not in {"10.0.0", "10.0.5"}:
        raise ValueError(f"Project requirements do not support KiCad {config.kicad_version}")
    source = source_bound_pcb_board_settings(root, config, source_hashes)
    if source is None:
        raise ValueError("Project-authored board thickness requires a hashed PCB source")
    thickness = configured_board_thickness_nm(source.document)
    if thickness is None:
        raise ValueError("Project-authored board thickness requires an explicit saved thickness")
    if requirement.minimum_thickness_nm <= thickness <= requirement.maximum_thickness_nm:
        return ()
    evidence = BoardThicknessEvidence(source, requirement)
    projection = project_board_thickness(evidence)
    return (
        BoardThicknessCandidate(
            rule_id=RULE_ID,
            subject=f"{source.board_path}#general/thickness",
            message=(
                f"Saved nominal board thickness {thickness} nm is outside the reviewed "
                f"range {requirement.minimum_thickness_nm}–{requirement.maximum_thickness_nm} nm."
            ),
            evidence=projection.evidence,
            source_evidence=evidence,
        ),
    )
