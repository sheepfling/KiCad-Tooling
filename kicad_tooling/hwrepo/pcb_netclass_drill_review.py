"""Review source-bound net-class drill floors."""

from pathlib import Path

from .design_lint_pcb_netclass_drill_evidence import (
    NetclassDrillCandidate,
    NetclassDrillEvidence,
    NetclassDrillScan,
)
from .pcb_drc_project_settings import source_bound_pcb_drc_project_settings
from .project_models import ProjectConfig
from .source_state_models import SourceHashInventory


def netclass_drill_candidates(
    root: Path, config: ProjectConfig, source_hashes: SourceHashInventory
) -> tuple[NetclassDrillCandidate, ...]:
    if config.kicad_version not in {"10.0.0", "10.0.5"}:
        return ()
    source = source_bound_pcb_drc_project_settings(root, config, source_hashes)
    if source is None:
        return ()
    scan = NetclassDrillScan(source)
    return tuple(
        NetclassDrillCandidate.from_source(NetclassDrillEvidence(scan, drill))
        for drill in scan.drills
    )
