"""Compare explicit differential-pair routing widths with the board track-width floor."""

from dataclasses import dataclass

from .pcb_drc_measurements import distance_nanometers
from .pcb_drc_project_settings import configured_minimum_track_width_nm
from .pcb_netclass_references import netclass_diff_pair_width_defaults


@dataclass(frozen=True, slots=True)
class NetclassDiffPairWidthBelowFloor:
    name: str
    width_nm: int
    minimum_nm: int


def netclass_diff_pair_widths_below_floor(
    document: str,
) -> tuple[NetclassDiffPairWidthBelowFloor, ...]:
    """Review positive explicit differential-pair widths below the board minimum."""
    minimum = configured_minimum_track_width_nm(document)
    if minimum is None:
        return ()
    result: list[NetclassDiffPairWidthBelowFloor] = []
    for name, value in netclass_diff_pair_width_defaults(document):
        if value is None:
            continue
        width = distance_nanometers(value, f"Net class {name} differential-pair width")
        if 0 < width < minimum:
            result.append(NetclassDiffPairWidthBelowFloor(name, width, minimum))
    return tuple(result)
