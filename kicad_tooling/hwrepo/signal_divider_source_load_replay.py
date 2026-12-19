"""Replay source load bounds in retained divider reports."""

from fractions import Fraction
from typing import TYPE_CHECKING

from .signal_divider_resistance_evidence import retained_divider_resistances
from .signal_divider_source_load import divider_source_current_bounds

if TYPE_CHECKING:
    from .signal_divider_models import SignalDividerCoverageEntry


def retained_source_load_matches(entry: "SignalDividerCoverageEntry") -> bool:
    limits, source, current, order = (
        entry.source_load_limits,
        entry.source_resistance,
        entry.input_current,
        entry.dc_resistor_order,
    )
    resistances = retained_divider_resistances(entry, order)
    if limits is None or source is None or order is None or resistances is None:
        return False
    try:
        low, high = divider_source_current_bounds(
            (entry.source_minimum_v, entry.source_maximum_v),
            *resistances,
            (entry.maximum_tolerance_percent[order[0]], entry.maximum_tolerance_percent[order[1]]),
            (source.minimum_ohms, source.maximum_ohms),
            (0, 0) if current is None else (current.minimum_a, current.maximum_a),
        )
        return (
            entry.calculated_source_current_minimum_a,
            entry.calculated_source_current_maximum_a,
        ) == (float(low), float(high)) and (
            entry.status != "COMPLETE"
            or (low >= Fraction(str(limits.minimum_a)) and high <= Fraction(str(limits.maximum_a)))
        )
    except (KeyError, OverflowError, ValueError):
        return False
