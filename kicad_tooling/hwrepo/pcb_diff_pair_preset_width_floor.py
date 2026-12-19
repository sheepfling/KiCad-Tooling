"""Compare explicit differential-pair width presets with the board-wide minimum."""

from dataclasses import dataclass

from .pcb_drc_measurements import distance_nanometers
from .pcb_drc_project_settings import configured_minimum_track_width_nm
from .pcb_routing_presets import explicit_diff_pair_width_presets


@dataclass(frozen=True, slots=True)
class DiffPairPresetWidthBelowFloor:
    width_nm: int
    minimum_nm: int


def diff_pair_preset_widths_below_floor(document: str) -> tuple[DiffPairPresetWidthBelowFloor, ...]:
    """Return distinct positive presets below the explicitly configured floor."""
    minimum = configured_minimum_track_width_nm(document)
    if minimum is None:
        return ()
    widths = {
        distance_nanometers(value, "Differential-pair width preset")
        for value in explicit_diff_pair_width_presets(document)
    }
    return tuple(
        DiffPairPresetWidthBelowFloor(width, minimum)
        for width in sorted(widths)
        if 0 < width < minimum
    )
