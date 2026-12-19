"""Review source-bound net-class via dimensions."""

from pathlib import Path

from .design_lint_pcb_netclass_annulus_evidence import (
    NetclassAnnulusCandidate,
    NetclassAnnulusEvidence,
    NetclassAnnulusScan,
)
from .pcb_drc_project_settings import source_bound_pcb_drc_project_settings
from .project_models import ProjectConfig
from .source_state_models import SourceHashInventory


def netclass_annulus_candidates(
    root: Path, config: ProjectConfig, source_hashes: SourceHashInventory
) -> tuple[NetclassAnnulusCandidate, ...]:
    if config.kicad_version not in {"10.0.0", "10.0.5"}:
        return ()
    source = source_bound_pcb_drc_project_settings(root, config, source_hashes)
    if source is None:
        return ()
    scan = NetclassAnnulusScan(source)
    return tuple(
        NetclassAnnulusCandidate.from_source(NetclassAnnulusEvidence(scan, annulus))
        for annulus in scan.annuli
    )
