"""Review source-bound board and local solder-paste ratio settings."""

from pathlib import Path

from .design_lint_pcb_paste_ratio_evidence import (
    DEFAULTS,
    RULE_ID,
    PasteRatioCandidate,
    PasteRatioEvidence,
    project_paste_ratio,
)
from .design_lint_policy_models import DesignLintPolicy
from .pcb_drc_board_settings import source_bound_pcb_board_settings
from .pcb_paste_ratio_source import paste_ratio_settings
from .project_models import ProjectConfig, ProjectKind
from .source_state_models import SourceHashInventory


def paste_ratio_candidates(
    root: Path, config: ProjectConfig, policy: DesignLintPolicy, source_hashes: SourceHashInventory
) -> tuple[PasteRatioCandidate, ...]:
    """Compare authored ratio limits against the board and effective overrides."""
    requirement = policy.pcb_paste_ratio_map
    if requirement is None or config.kind not in {ProjectKind.PCB, ProjectKind.PCB_ONLY}:
        return ()
    if config.kicad_version not in DEFAULTS:
        raise ValueError(f"Project requirements do not support KiCad {config.kicad_version}")
    source = source_bound_pcb_board_settings(root, config, source_hashes)
    if source is None:
        raise ValueError("Paste ratio requires a hashed PCB source")
    board, overrides = paste_ratio_settings(source.document)
    scopes: list[tuple[str | None, int]] = [
        (None, DEFAULTS[config.kicad_version] if board is None else board)
    ]
    scopes.extend((endpoint, value) for endpoint, value, _ in overrides)
    result: list[PasteRatioCandidate] = []
    for endpoint, value in scopes:
        if requirement.accepts(value):
            continue
        evidence = PasteRatioEvidence(source, requirement, endpoint)
        subject = "board" if endpoint is None else f"pad {endpoint}"
        result.append(
            PasteRatioCandidate(
                rule_id=RULE_ID,
                subject=f"{source.board_path}#paste-ratio:{subject}",
                message=(
                    f"Solder-paste ratio for {subject} is {value} ppm, outside the reviewed "
                    f"{requirement.minimum_ratio_ppm}–{requirement.maximum_ratio_ppm} ppm range. "
                    "Review aperture dimensions and local overrides."
                ),
                evidence=project_paste_ratio(evidence).evidence,
                source_evidence=evidence,
            )
        )
    return tuple(result)
