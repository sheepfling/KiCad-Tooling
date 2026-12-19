"""Review source-bound board and local solder-paste margin settings."""

from pathlib import Path

from .design_lint_pcb_paste_margin_evidence import (
    DEFAULTS,
    RULE_ID,
    PasteMarginCandidate,
    PasteMarginEvidence,
    project_paste_margin,
)
from .design_lint_policy_models import DesignLintPolicy
from .pcb_drc_board_settings import source_bound_pcb_board_settings
from .pcb_paste_margin_source import paste_margin_settings
from .project_models import ProjectConfig, ProjectKind
from .source_state_models import SourceHashInventory


def paste_margin_candidates(
    root: Path, config: ProjectConfig, policy: DesignLintPolicy, source_hashes: SourceHashInventory
) -> tuple[PasteMarginCandidate, ...]:
    """Compare authored margin limits against the board and effective overrides."""
    requirement = policy.pcb_paste_margin_map
    if requirement is None or config.kind not in {ProjectKind.PCB, ProjectKind.PCB_ONLY}:
        return ()
    if config.kicad_version not in DEFAULTS:
        raise ValueError(f"Project requirements do not support KiCad {config.kicad_version}")
    source = source_bound_pcb_board_settings(root, config, source_hashes)
    if source is None:
        raise ValueError("Paste margin requires a hashed PCB source")
    board, overrides = paste_margin_settings(source.document)
    scopes: list[tuple[str | None, int]] = [
        (None, DEFAULTS[config.kicad_version] if board is None else board)
    ]
    scopes.extend((endpoint, value) for endpoint, value, _ in overrides)
    result: list[PasteMarginCandidate] = []
    for endpoint, value in scopes:
        if requirement.accepts(value):
            continue
        evidence = PasteMarginEvidence(source, requirement, endpoint)
        subject = "board" if endpoint is None else f"pad {endpoint}"
        result.append(
            PasteMarginCandidate(
                rule_id=RULE_ID,
                subject=f"{source.board_path}#paste-margin:{subject}",
                message=(
                    f"Solder-paste margin for {subject} is {value} nm, outside the reviewed "
                    f"{requirement.minimum_margin_nm}–{requirement.maximum_margin_nm} nm range. "
                    "Review aperture dimensions and local overrides."
                ),
                evidence=project_paste_margin(evidence).evidence,
                source_evidence=evidence,
            )
        )
    return tuple(result)
