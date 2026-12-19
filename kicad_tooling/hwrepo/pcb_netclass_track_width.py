"""Compare explicit net-class routing widths to the board-wide DRC floor."""

from dataclasses import dataclass

from .pcb_drc_measurements import distance_nanometers
from .pcb_drc_project_settings import configured_minimum_track_width_nm
from .pcb_netclass_references import netclass_track_width_defaults


@dataclass(frozen=True, slots=True)
class NetclassTrackWidth:
    name: str
    width_nm: int
    minimum_nm: int


def under_minimum_netclass_track_widths(document: str) -> tuple[NetclassTrackWidth, ...]:
    """Identify explicit routing defaults below an explicit board-wide floor."""
    minimum = configured_minimum_track_width_nm(document)
    if minimum is None:
        return ()
    result: list[NetclassTrackWidth] = []
    for name, track_width in netclass_track_width_defaults(document):
        if track_width is None:
            continue
        width = distance_nanometers(track_width, f"Net class {name} track width")
        # Zero can represent an unset or inherited routing default.
        if 0 < width < minimum:
            result.append(NetclassTrackWidth(name, width, minimum))
    return tuple(result)
