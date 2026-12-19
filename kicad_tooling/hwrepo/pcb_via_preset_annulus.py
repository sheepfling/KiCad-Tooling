"""Review via routing presets with nonpositive nominal annuli."""

from dataclasses import dataclass

from .pcb_via_preset_dimensions import via_preset_dimensions


@dataclass(frozen=True, slots=True, order=True)
class NonpositiveViaPreset:
    diameter_nm: int
    drill_nm: int


def nonpositive_via_presets(document: str) -> tuple[NonpositiveViaPreset, ...]:
    """Return distinct positive dimension pairs whose diameter is at most the drill."""
    pairs = via_preset_dimensions(document)
    return tuple(
        NonpositiveViaPreset(diameter, drill) for diameter, drill in pairs if 0 < diameter <= drill
    )
