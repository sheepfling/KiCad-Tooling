"""Compare explicit via presets with board-wide diameter and drill floors."""

from dataclasses import dataclass

from .pcb_drc_measurements import distance_nanometers
from .pcb_drc_project_settings import (
    configured_minimum_plated_hole_drill_nm,
    configured_minimum_via_diameter_nm,
)
from .pcb_routing_presets import explicit_via_presets


@dataclass(frozen=True, slots=True, order=True)
class ViaPresetBelowFloor:
    diameter_nm: int
    drill_nm: int
    dimension: str
    minimum_nm: int


def via_presets_below_floor(document: str) -> tuple[ViaPresetBelowFloor, ...]:
    """Review positive explicit dimensions below their matching board floors."""
    diameter_floor = configured_minimum_via_diameter_nm(document)
    drill_floor = configured_minimum_plated_hole_drill_nm(document)
    findings: set[ViaPresetBelowFloor] = set()
    for raw_diameter, raw_drill in explicit_via_presets(document):
        diameter = distance_nanometers(raw_diameter, "Via preset diameter")
        drill = distance_nanometers(raw_drill, "Via preset drill")
        for dimension, value, minimum in (
            ("diameter", diameter, diameter_floor),
            ("drill", drill, drill_floor),
        ):
            if minimum is not None and 0 < value < minimum:
                findings.add(ViaPresetBelowFloor(diameter, drill, dimension, minimum))
    return tuple(sorted(findings))
