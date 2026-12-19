"""Review via routing presets with nonpositive nominal annuli."""

from dataclasses import dataclass

from .pcb_drc_measurements import distance_nanometers
from .pcb_routing_presets import explicit_via_presets


@dataclass(frozen=True, slots=True, order=True)
class NonpositiveViaPreset:
    diameter_nm: int
    drill_nm: int


def nonpositive_via_presets(document: str) -> tuple[NonpositiveViaPreset, ...]:
    """Return distinct positive dimension pairs whose diameter is at most the drill."""
    pairs = {
        (
            distance_nanometers(diameter, "Via preset diameter"),
            distance_nanometers(drill, "Via preset drill"),
        )
        for diameter, drill in explicit_via_presets(document)
    }
    return tuple(
        NonpositiveViaPreset(diameter, drill)
        for diameter, drill in sorted(pairs)
        if 0 < diameter <= drill
    )
