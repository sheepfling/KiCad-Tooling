"""Compare explicit net-class routing widths to the board-wide DRC floor."""

from dataclasses import dataclass

from .pcb_drc_measurements import distance_nanometers
from .pcb_drc_project_settings import configured_minimum_track_width_nm
from .pcb_netclass_references import pcb_netclass_definitions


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
    for item in pcb_netclass_definitions(document):
        if item.track_width is None:
            continue
        width = distance_nanometers(item.track_width, f"Net class {item.name} track width")
        # Zero can represent an unset or inherited routing default.
        if 0 < width < minimum:
            result.append(NetclassTrackWidth(item.name, width, minimum))
    return tuple(result)
