"""Compare explicit differential-pair routing widths with the board track-width floor."""

from dataclasses import dataclass

from .pcb_drc_measurements import distance_nanometers
from .pcb_drc_project_settings import configured_minimum_track_width_nm
from .pcb_netclass_references import pcb_netclass_definitions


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
    for item in pcb_netclass_definitions(document):
        if item.diff_pair_width is None:
            continue
        width = distance_nanometers(
            item.diff_pair_width, f"Net class {item.name} differential-pair width"
        )
        if 0 < width < minimum:
            result.append(NetclassDiffPairWidthBelowFloor(item.name, width, minimum))
    return tuple(result)
