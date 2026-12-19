"""Replay the negative clamp bound from retained divider evidence."""

from fractions import Fraction
from typing import TYPE_CHECKING

from .signal_divider_lower_clamp import divider_lower_clamp_current
from .signal_divider_resistance_evidence import retained_divider_resistances

if TYPE_CHECKING:
    from .signal_divider_models import SignalDividerCoverageEntry


def retained_lower_clamp_matches(entry: "SignalDividerCoverageEntry") -> bool:
    clamp, source, order = (
        entry.lower_clamp,
        entry.source_resistance,
        entry.lower_clamp_resistor_order,
    )
    resistances = retained_divider_resistances(entry, order)
    if clamp is None or source is None or order is None or resistances is None:
        return False
    try:
        current = entry.input_current
        exact = divider_lower_clamp_current(
            entry.source_minimum_v,
            *resistances,
            entry.maximum_tolerance_percent[order[0]],
            entry.maximum_tolerance_percent[order[1]],
            source.minimum_ohms,
            source.maximum_ohms,
            0 if current is None else current.maximum_a,
            clamp.clamp_below_reference_v,
        )
        return entry.calculated_lower_clamp_current_a == float(exact) and (
            entry.status != "COMPLETE" or exact <= Fraction(str(clamp.maximum_injection_a))
        )
    except (KeyError, ValueError, OverflowError):
        return False
