"""Compare explicit through-via routing defaults with the board diameter floor."""

from dataclasses import dataclass

from .pcb_drc_measurements import distance_nanometers
from .pcb_drc_project_settings import configured_minimum_via_diameter_nm
from .pcb_netclass_references import netclass_via_defaults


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
    for name, via_diameter, _ in netclass_via_defaults(document):
        if via_diameter is None:
            continue
        diameter = distance_nanometers(via_diameter, f"Net class {name} via diameter")
        if 0 < diameter < minimum:
            result.append(NetclassViaDiameterBelowFloor(name, diameter, minimum))
    return tuple(result)
