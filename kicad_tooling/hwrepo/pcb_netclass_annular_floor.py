"""Compare positive nominal net-class annuli with the explicit board floor."""

from dataclasses import dataclass

from .pcb_drc_measurements import distance_nanometers
from .pcb_drc_project_settings import configured_minimum_via_annular_width_nm
from .pcb_netclass_references import pcb_netclass_definitions


@dataclass(frozen=True, slots=True)
class NetclassAnnulusBelowFloor:
    name: str
    diameter_nm: int
    drill_nm: int
    minimum_nm: int


def netclass_annuli_below_floor(document: str) -> tuple[NetclassAnnulusBelowFloor, ...]:
    """Compare twice the radial annulus without rounding half-nanometer values."""
    minimum = configured_minimum_via_annular_width_nm(document)
    if minimum is None or minimum == 0:
        return ()
    result: list[NetclassAnnulusBelowFloor] = []
    for item in pcb_netclass_definitions(document):
        if item.via_diameter is None or item.via_drill is None:
            continue
        diameter = distance_nanometers(item.via_diameter, "Net-class via diameter")
        drill = distance_nanometers(item.via_drill, "Net-class via drill")
        if diameter and drill and 0 < diameter - drill < 2 * minimum:
            result.append(NetclassAnnulusBelowFloor(item.name, diameter, drill, minimum))
    return tuple(result)
