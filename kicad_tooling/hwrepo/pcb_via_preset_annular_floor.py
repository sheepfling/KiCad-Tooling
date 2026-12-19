"""Compare nominal via preset annuli with the explicit board minimum."""

from dataclasses import dataclass

from .pcb_drc_project_settings import configured_minimum_via_annular_width_nm
from .pcb_via_preset_dimensions import via_preset_dimensions


@dataclass(frozen=True, slots=True, order=True)
class ViaPresetAnnularFloor:
    diameter_nm: int
    drill_nm: int
    minimum_nm: int


def via_preset_annuli_below_floor(document: str) -> tuple[ViaPresetAnnularFloor, ...]:
    """Compare twice the annulus to preserve half-nanometer boundaries."""
    minimum = configured_minimum_via_annular_width_nm(document)
    if minimum is None or minimum == 0:
        return ()
    return tuple(
        ViaPresetAnnularFloor(diameter, drill, minimum)
        for diameter, drill in via_preset_dimensions(document)
        if 0 < diameter - drill < 2 * minimum and drill > 0
    )
