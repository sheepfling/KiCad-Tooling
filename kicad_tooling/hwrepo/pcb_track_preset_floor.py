"""Compare explicit track-width presets with the board-wide minimum."""

from dataclasses import dataclass

from .pcb_drc_measurements import distance_nanometers
from .pcb_drc_project_settings import configured_minimum_track_width_nm
from .pcb_routing_presets import explicit_track_width_presets


@dataclass(frozen=True, slots=True)
class TrackPresetBelowFloor:
    width_nm: int
    minimum_nm: int


def track_presets_below_floor(document: str) -> tuple[TrackPresetBelowFloor, ...]:
    """Return distinct positive presets below the explicitly configured floor."""
    minimum = configured_minimum_track_width_nm(document)
    if minimum is None:
        return ()
    widths = {
        distance_nanometers(value, "Track-width preset")
        for value in explicit_track_width_presets(document)
    }
    return tuple(
        TrackPresetBelowFloor(width, minimum) for width in sorted(widths) if 0 < width < minimum
    )
