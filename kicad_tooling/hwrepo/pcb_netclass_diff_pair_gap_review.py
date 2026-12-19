"""Review source-bound net-class differential-pair gaps."""

from pathlib import Path

from .design_lint_pcb_netclass_diff_pair_gap_evidence import (
    NetclassDiffPairGapCandidate,
    NetclassDiffPairGapEvidence,
    NetclassDiffPairGapScan,
)
from .pcb_drc_project_settings import source_bound_pcb_drc_project_settings
from .project_models import ProjectConfig
from .source_state_models import SourceHashInventory


def netclass_diff_pair_gap_candidates(
    root: Path, config: ProjectConfig, source_hashes: SourceHashInventory
) -> tuple[NetclassDiffPairGapCandidate, ...]:
    if config.kicad_version not in {"10.0.0", "10.0.5"}:
        return ()
    source = source_bound_pcb_drc_project_settings(root, config, source_hashes)
    if source is None:
        return ()
    scan = NetclassDiffPairGapScan(source)
    return tuple(
        NetclassDiffPairGapCandidate.from_source(NetclassDiffPairGapEvidence(scan, diff_pair_gap))
        for diff_pair_gap in scan.gaps
    )
