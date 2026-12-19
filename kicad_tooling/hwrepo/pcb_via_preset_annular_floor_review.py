"""Review source-bound via preset annular floors."""

from pathlib import Path

from .design_lint_pcb_via_preset_annular_floor_evidence import (
    ViaPresetAnnularFloorCandidate,
    ViaPresetAnnularFloorEvidence,
    ViaPresetAnnularFloorScan,
)
from .pcb_drc_project_settings import source_bound_pcb_drc_project_settings
from .project_models import ProjectConfig
from .source_state_models import SourceHashInventory


def via_preset_annular_floor_candidates(
    root: Path, config: ProjectConfig, source_hashes: SourceHashInventory
) -> tuple[ViaPresetAnnularFloorCandidate, ...]:
    if config.kicad_version not in {"10.0.0", "10.0.5"}:
        return ()
    source = source_bound_pcb_drc_project_settings(root, config, source_hashes)
    if source is None:
        return ()
    scan = ViaPresetAnnularFloorScan(source)
    return tuple(
        ViaPresetAnnularFloorCandidate.from_source(ViaPresetAnnularFloorEvidence(scan, preset))
        for preset in scan.presets
    )
