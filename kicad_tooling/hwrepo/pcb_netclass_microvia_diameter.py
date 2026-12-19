"""Compare explicit microvia routing defaults with the board diameter floor."""

from dataclasses import dataclass

from .pcb_drc_measurements import distance_nanometers
from .pcb_drc_project_settings import configured_minimum_microvia_diameter_nm
from .pcb_netclass_references import netclass_microvia_diameter_defaults


@dataclass(frozen=True, slots=True)
class NetclassMicroviaDiameterBelowFloor:
    name: str
    diameter_nm: int
    minimum_nm: int


def netclass_microvia_diameters_below_floor(
    document: str,
) -> tuple[NetclassMicroviaDiameterBelowFloor, ...]:
    """Review positive explicit microvia diameters below the board minimum."""
    minimum = configured_minimum_microvia_diameter_nm(document)
    if minimum is None:
        return ()
    result: list[NetclassMicroviaDiameterBelowFloor] = []
    for name, via_diameter in netclass_microvia_diameter_defaults(document):
        if via_diameter is None:
            continue
        diameter = distance_nanometers(via_diameter, f"Net class {name} microvia diameter")
        if 0 < diameter < minimum:
            result.append(NetclassMicroviaDiameterBelowFloor(name, diameter, minimum))
    return tuple(result)
