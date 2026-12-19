"""Compare explicit clearance routing defaults with the board clearance floor."""

from dataclasses import dataclass

from .pcb_drc_measurements import distance_nanometers
from .pcb_drc_project_settings import configured_minimum_clearance_nm
from .pcb_netclass_references import netclass_clearance_defaults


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
    for name, value in netclass_clearance_defaults(document):
        if value is None:
            continue
        clearance = distance_nanometers(value, f"Net class {name} clearance")
        if 0 < clearance < minimum:
            result.append(NetclassClearanceBelowFloor(name, clearance, minimum))
    return tuple(result)
