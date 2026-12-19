"""Compare explicit differential-pair gap presets with the board-wide minimum."""

from dataclasses import dataclass

from .pcb_drc_measurements import distance_nanometers
from .pcb_drc_project_settings import configured_minimum_clearance_nm
from .pcb_routing_presets import explicit_diff_pair_gap_presets


@dataclass(frozen=True, slots=True)
class DiffPairPresetGapBelowFloor:
    gap_nm: int
    minimum_nm: int


def diff_pair_preset_gaps_below_floor(document: str) -> tuple[DiffPairPresetGapBelowFloor, ...]:
    """Return distinct positive presets below the explicitly configured floor."""
    minimum = configured_minimum_clearance_nm(document)
    if minimum is None:
        return ()
    gaps = {
        distance_nanometers(value, "Differential-pair gap preset")
        for value in explicit_diff_pair_gap_presets(document)
        if value is not None
    }
    return tuple(
        DiffPairPresetGapBelowFloor(gap, minimum) for gap in sorted(gaps) if 0 < gap < minimum
    )
