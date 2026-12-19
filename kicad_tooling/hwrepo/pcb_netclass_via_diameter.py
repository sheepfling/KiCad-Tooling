"""Compare explicit through-via routing defaults with the board diameter floor."""

from dataclasses import dataclass

from .pcb_drc_measurements import distance_nanometers
from .pcb_drc_project_settings import configured_minimum_via_diameter_nm
from .pcb_netclass_references import pcb_netclass_definitions


@dataclass(frozen=True, slots=True)
class NetclassViaDiameterBelowFloor:
    name: str
    diameter_nm: int
    minimum_nm: int


def netclass_via_diameters_below_floor(document: str) -> tuple[NetclassViaDiameterBelowFloor, ...]:
    """Review positive explicit through-via diameters below the board minimum."""
    minimum = configured_minimum_via_diameter_nm(document)
    if minimum is None:
        return ()
    result: list[NetclassViaDiameterBelowFloor] = []
    for item in pcb_netclass_definitions(document):
        if item.via_diameter is None:
            continue
        diameter = distance_nanometers(item.via_diameter, f"Net class {item.name} via diameter")
        if 0 < diameter < minimum:
            result.append(NetclassViaDiameterBelowFloor(item.name, diameter, minimum))
    return tuple(result)
