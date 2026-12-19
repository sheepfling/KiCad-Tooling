"""Review source-bound differential-pair width presets."""

from pathlib import Path

from .design_lint_pcb_diff_pair_preset_width_floor_evidence import (
    DiffPairPresetWidthFloorCandidate,
    DiffPairPresetWidthFloorEvidence,
    DiffPairPresetWidthFloorScan,
)
from .pcb_drc_project_settings import source_bound_pcb_drc_project_settings
from .project_models import ProjectConfig
from .source_state_models import SourceHashInventory


def diff_pair_preset_width_floor_candidates(
    root: Path, config: ProjectConfig, source_hashes: SourceHashInventory
) -> tuple[DiffPairPresetWidthFloorCandidate, ...]:
    if config.kicad_version not in {"10.0.0", "10.0.5"}:
        return ()
    source = source_bound_pcb_drc_project_settings(root, config, source_hashes)
    if source is None:
        return ()
    scan = DiffPairPresetWidthFloorScan(source)
    return tuple(
        DiffPairPresetWidthFloorCandidate.from_source(
            DiffPairPresetWidthFloorEvidence(scan, preset)
        )
        for preset in scan.presets
    )
