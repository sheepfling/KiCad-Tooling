"""Review source-bound net-class microvia diameters."""

from pathlib import Path

from .design_lint_pcb_netclass_microvia_diameter_evidence import (
    NetclassMicroviaDiameterCandidate,
    NetclassMicroviaDiameterEvidence,
    NetclassMicroviaDiameterScan,
)
from .pcb_drc_project_settings import source_bound_pcb_drc_project_settings
from .project_models import ProjectConfig
from .source_state_models import SourceHashInventory


def netclass_microvia_diameter_candidates(
    root: Path, config: ProjectConfig, source_hashes: SourceHashInventory
) -> tuple[NetclassMicroviaDiameterCandidate, ...]:
    if config.kicad_version not in {"10.0.0", "10.0.5"}:
        return ()
    source = source_bound_pcb_drc_project_settings(root, config, source_hashes)
    if source is None:
        return ()
    scan = NetclassMicroviaDiameterScan(source)
    return tuple(
        NetclassMicroviaDiameterCandidate.from_source(
            NetclassMicroviaDiameterEvidence(scan, diameter)
        )
        for diameter in scan.diameters
    )
