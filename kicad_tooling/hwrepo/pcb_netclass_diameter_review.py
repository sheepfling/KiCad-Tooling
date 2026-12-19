"""Review source-bound net-class via diameters."""

from pathlib import Path

from .design_lint_pcb_netclass_diameter_evidence import (
    NetclassDiameterCandidate,
    NetclassDiameterEvidence,
    NetclassDiameterScan,
)
from .pcb_drc_project_settings import source_bound_pcb_drc_project_settings
from .project_models import ProjectConfig
from .source_state_models import SourceHashInventory


def netclass_diameter_candidates(
    root: Path, config: ProjectConfig, source_hashes: SourceHashInventory
) -> tuple[NetclassDiameterCandidate, ...]:
    if config.kicad_version not in {"10.0.0", "10.0.5"}:
        return ()
    source = source_bound_pcb_drc_project_settings(root, config, source_hashes)
    if source is None:
        return ()
    scan = NetclassDiameterScan(source)
    return tuple(
        NetclassDiameterCandidate.from_source(NetclassDiameterEvidence(scan, diameter))
        for diameter in scan.diameters
    )
