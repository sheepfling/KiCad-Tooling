"""Compare differential-pair via gap defaults with the board clearance floor."""

from dataclasses import dataclass

from .pcb_drc_measurements import distance_nanometers
from .pcb_drc_project_settings import configured_minimum_clearance_nm
from .pcb_netclass_references import netclass_diff_pair_via_gap_defaults


@dataclass(frozen=True, slots=True)
class NetclassDiffPairViaGapBelowFloor:
    name: str
    gap_nm: int
    minimum_nm: int


def netclass_diff_pair_via_gaps_below_floor(
    document: str,
) -> tuple[NetclassDiffPairViaGapBelowFloor, ...]:
    """Review positive explicit gap defaults below the board clearance minimum."""
    minimum = configured_minimum_clearance_nm(document)
    if minimum is None:
        return ()
    result: list[NetclassDiffPairViaGapBelowFloor] = []
    for name, value in netclass_diff_pair_via_gap_defaults(document):
        if value is None:
            continue
        gap = distance_nanometers(value, f"Net class {name} differential-pair via gap")
        if 0 < gap < minimum:
            result.append(NetclassDiffPairViaGapBelowFloor(name, gap, minimum))
    return tuple(result)
