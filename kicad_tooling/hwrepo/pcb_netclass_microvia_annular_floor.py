"""Compare positive nominal net-class annuli with the explicit board floor."""

from dataclasses import dataclass

from .pcb_drc_measurements import distance_nanometers
from .pcb_drc_project_settings import configured_minimum_via_annular_width_nm
from .pcb_netclass_references import netclass_via_defaults


@dataclass(frozen=True, slots=True)
class NetclassMicroviaAnnulusBelowFloor:
    name: str
    diameter_nm: int
    drill_nm: int
    minimum_nm: int


def netclass_microvia_annuli_below_floor(
    document: str,
) -> tuple[NetclassMicroviaAnnulusBelowFloor, ...]:
    """Compare twice the radial annulus without rounding half-nanometer values."""
    minimum = configured_minimum_via_annular_width_nm(document)
    if minimum is None or minimum == 0:
        return ()
    result: list[NetclassMicroviaAnnulusBelowFloor] = []
    for name, via_diameter, via_drill in netclass_via_defaults(document, micro=True):
        if via_diameter is None or via_drill is None:
            continue
        diameter = distance_nanometers(via_diameter, "Net-class microvia diameter")
        drill = distance_nanometers(via_drill, "Net-class microvia drill")
        if diameter and drill and 0 < diameter - drill < 2 * minimum:
            result.append(NetclassMicroviaAnnulusBelowFloor(name, diameter, drill, minimum))
    return tuple(result)
