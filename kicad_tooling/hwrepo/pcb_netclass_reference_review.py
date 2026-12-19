"""Review explicit net-class references in the source-bound project file."""

from pathlib import Path

from .design_lint_pcb_netclass_reference_evidence import (
    NetclassReferenceCandidate,
    NetclassReferenceEvidence,
    NetclassReferenceScan,
)
from .pcb_drc_project_settings import source_bound_pcb_drc_project_settings
from .project_models import ProjectConfig
from .source_state_models import SourceHashInventory


def undefined_netclass_candidates(
    root: Path, config: ProjectConfig, source_hashes: SourceHashInventory
) -> tuple[NetclassReferenceCandidate, ...]:
    """Review references only for audited KiCad project versions."""
    if config.kicad_version not in {"10.0.0", "10.0.5"}:
        return ()
    source = source_bound_pcb_drc_project_settings(root, config, source_hashes)
    if source is None:
        return ()
    scan = NetclassReferenceScan(source)
    return tuple(
        NetclassReferenceCandidate.from_source(NetclassReferenceEvidence(scan, ref))
        for ref in scan.references
    )
