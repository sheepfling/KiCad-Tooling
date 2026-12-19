"""Review source-bound net-class differential-pair widths."""

from pathlib import Path

from .design_lint_pcb_netclass_diff_pair_width_evidence import (
    NetclassDiffPairWidthCandidate,
    NetclassDiffPairWidthEvidence,
    NetclassDiffPairWidthScan,
)
from .pcb_drc_project_settings import source_bound_pcb_drc_project_settings
from .project_models import ProjectConfig
from .source_state_models import SourceHashInventory


def netclass_diff_pair_width_candidates(
    root: Path, config: ProjectConfig, source_hashes: SourceHashInventory
) -> tuple[NetclassDiffPairWidthCandidate, ...]:
    if config.kicad_version not in {"10.0.0", "10.0.5"}:
        return ()
    source = source_bound_pcb_drc_project_settings(root, config, source_hashes)
    if source is None:
        return ()
    scan = NetclassDiffPairWidthScan(source)
    return tuple(
        NetclassDiffPairWidthCandidate.from_source(
            NetclassDiffPairWidthEvidence(scan, diff_pair_width)
        )
        for diff_pair_width in scan.widths
    )
