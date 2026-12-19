"""Compare explicit clearance routing defaults with the board clearance floor."""

from dataclasses import dataclass

from .pcb_drc_measurements import distance_nanometers
from .pcb_drc_project_settings import configured_minimum_clearance_nm
from .pcb_netclass_references import pcb_netclass_definitions


@dataclass(frozen=True, slots=True)
class NetclassClearanceBelowFloor:
    name: str
    clearance_nm: int
    minimum_nm: int


def netclass_clearances_below_floor(document: str) -> tuple[NetclassClearanceBelowFloor, ...]:
    """Review positive explicit copper clearances below the board minimum."""
    minimum = configured_minimum_clearance_nm(document)
    if minimum is None:
        return ()
    result: list[NetclassClearanceBelowFloor] = []
    for item in pcb_netclass_definitions(document):
        if item.clearance is None:
            continue
        clearance = distance_nanometers(item.clearance, f"Net class {item.name} clearance")
        if 0 < clearance < minimum:
            result.append(NetclassClearanceBelowFloor(item.name, clearance, minimum))
    return tuple(result)
