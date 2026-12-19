"""Review source-bound net-class routing defaults against the board minimum."""

from pathlib import Path

from .design_lint_pcb_netclass_width_evidence import (
    NetclassWidthCandidate,
    NetclassWidthEvidence,
    NetclassWidthScan,
)
from .pcb_drc_project_settings import source_bound_pcb_drc_project_settings
from .project_models import ProjectConfig
from .source_state_models import SourceHashInventory


def netclass_width_candidates(
    root: Path, config: ProjectConfig, source_hashes: SourceHashInventory
) -> tuple[NetclassWidthCandidate, ...]:
    """Compare only explicit widths and an explicit minimum on reviewed versions."""
    if config.kicad_version not in {"10.0.0", "10.0.5"}:
        return ()
    source = source_bound_pcb_drc_project_settings(root, config, source_hashes)
    if source is None:
        return ()
    scan = NetclassWidthScan(source)
    return tuple(
        NetclassWidthCandidate.from_source(NetclassWidthEvidence(scan, width))
        for width in scan.widths
    )
