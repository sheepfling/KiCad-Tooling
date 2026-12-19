"""Review source-bound net-class annular floors."""

from pathlib import Path

from .design_lint_pcb_netclass_annular_floor_evidence import (
    NetclassAnnularFloorCandidate,
    NetclassAnnularFloorEvidence,
    NetclassAnnularFloorScan,
)
from .pcb_drc_project_settings import source_bound_pcb_drc_project_settings
from .project_models import ProjectConfig
from .source_state_models import SourceHashInventory


def netclass_annular_floor_candidates(
    root: Path, config: ProjectConfig, source_hashes: SourceHashInventory
) -> tuple[NetclassAnnularFloorCandidate, ...]:
    if config.kicad_version not in {"10.0.0", "10.0.5"}:
        return ()
    source = source_bound_pcb_drc_project_settings(root, config, source_hashes)
    if source is None:
        return ()
    scan = NetclassAnnularFloorScan(source)
    return tuple(
        NetclassAnnularFloorCandidate.from_source(NetclassAnnularFloorEvidence(scan, annulus))
        for annulus in scan.annuli
    )
