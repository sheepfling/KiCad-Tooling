"""Normalize explicit via preset dimensions for PCB settings reviews."""

from .pcb_drc_measurements import distance_nanometers
from .pcb_routing_presets import explicit_via_presets


def via_preset_dimensions(document: str) -> tuple[tuple[int, int], ...]:
    """Return distinct integer-nanometer diameter and drill pairs in stable order."""
    return tuple(
        sorted(
            {
                (
                    distance_nanometers(diameter, "Via preset diameter"),
                    distance_nanometers(drill, "Via preset drill"),
                )
                for diameter, drill in explicit_via_presets(document)
            }
        )
    )
