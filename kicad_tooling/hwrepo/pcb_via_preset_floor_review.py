"""Review source-bound via preset dimension floors."""

from pathlib import Path

from .design_lint_pcb_via_preset_floor_evidence import (
    ViaPresetFloorCandidate,
    ViaPresetFloorEvidence,
    ViaPresetFloorScan,
)
from .pcb_drc_project_settings import source_bound_pcb_drc_project_settings
from .project_models import ProjectConfig
from .source_state_models import SourceHashInventory


def via_preset_floor_candidates(
    root: Path, config: ProjectConfig, source_hashes: SourceHashInventory
) -> tuple[ViaPresetFloorCandidate, ...]:
    if config.kicad_version not in {"10.0.0", "10.0.5"}:
        return ()
    source = source_bound_pcb_drc_project_settings(root, config, source_hashes)
    if source is None:
        return ()
    scan = ViaPresetFloorScan(source)
    return tuple(
        ViaPresetFloorCandidate.from_source(ViaPresetFloorEvidence(scan, preset))
        for preset in scan.presets
    )
