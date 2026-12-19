"""Review source-bound differential-pair gap presets."""

from pathlib import Path

from .design_lint_pcb_diff_pair_preset_gap_floor_evidence import (
    DiffPairPresetGapFloorCandidate,
    DiffPairPresetGapFloorEvidence,
    DiffPairPresetGapFloorScan,
)
from .pcb_drc_project_settings import source_bound_pcb_drc_project_settings
from .project_models import ProjectConfig
from .source_state_models import SourceHashInventory


def diff_pair_preset_gap_floor_candidates(
    root: Path, config: ProjectConfig, source_hashes: SourceHashInventory
) -> tuple[DiffPairPresetGapFloorCandidate, ...]:
    if config.kicad_version not in {"10.0.0", "10.0.5"}:
        return ()
    source = source_bound_pcb_drc_project_settings(root, config, source_hashes)
    if source is None:
        return ()
    scan = DiffPairPresetGapFloorScan(source)
    return tuple(
        DiffPairPresetGapFloorCandidate.from_source(DiffPairPresetGapFloorEvidence(scan, preset))
        for preset in scan.presets
    )
