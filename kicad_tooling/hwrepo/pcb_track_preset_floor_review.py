"""Review source-bound track-width presets."""

from pathlib import Path

from .design_lint_pcb_track_preset_floor_evidence import (
    TrackPresetFloorCandidate,
    TrackPresetFloorEvidence,
    TrackPresetFloorScan,
)
from .pcb_drc_project_settings import source_bound_pcb_drc_project_settings
from .project_models import ProjectConfig
from .source_state_models import SourceHashInventory


def track_preset_floor_candidates(
    root: Path, config: ProjectConfig, source_hashes: SourceHashInventory
) -> tuple[TrackPresetFloorCandidate, ...]:
    if config.kicad_version not in {"10.0.0", "10.0.5"}:
        return ()
    source = source_bound_pcb_drc_project_settings(root, config, source_hashes)
    if source is None:
        return ()
    scan = TrackPresetFloorScan(source)
    return tuple(
        TrackPresetFloorCandidate.from_source(TrackPresetFloorEvidence(scan, preset))
        for preset in scan.presets
    )
