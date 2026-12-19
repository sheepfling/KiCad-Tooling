"""Review source-bound net-class clearances."""

from pathlib import Path

from .design_lint_pcb_netclass_clearance_evidence import (
    NetclassClearanceCandidate,
    NetclassClearanceEvidence,
    NetclassClearanceScan,
)
from .pcb_drc_project_settings import source_bound_pcb_drc_project_settings
from .project_models import ProjectConfig
from .source_state_models import SourceHashInventory


def netclass_clearance_candidates(
    root: Path, config: ProjectConfig, source_hashes: SourceHashInventory
) -> tuple[NetclassClearanceCandidate, ...]:
    if config.kicad_version not in {"10.0.0", "10.0.5"}:
        return ()
    source = source_bound_pcb_drc_project_settings(root, config, source_hashes)
    if source is None:
        return ()
    scan = NetclassClearanceScan(source)
    return tuple(
        NetclassClearanceCandidate.from_source(NetclassClearanceEvidence(scan, clearance))
        for clearance in scan.clearances
    )
