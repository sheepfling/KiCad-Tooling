"""Validate retained single-fault divider evidence."""

from fractions import Fraction
from typing import TYPE_CHECKING

from .signal_divider_faults import divider_single_fault_bounds
from .signal_divider_resistance_evidence import retained_divider_resistances

if TYPE_CHECKING:
    from .signal_divider_models import SignalDividerCoverageEntry


def retained_faults_match(entry: "SignalDividerCoverageEntry") -> bool:
    """Replay all four faults and their exact window comparisons."""
    limits, source, current, order = (
        entry.fault_limits,
        entry.source_resistance,
        entry.input_current,
        entry.dc_resistor_order,
    )
    resistances = retained_divider_resistances(entry, order)
    if limits is None or source is None or order is None or resistances is None:
        return False
    try:
        bounds = divider_single_fault_bounds(
            (entry.source_minimum_v, entry.source_maximum_v),
            *resistances,
            (entry.maximum_tolerance_percent[order[0]], entry.maximum_tolerance_percent[order[1]]),
            (source.minimum_ohms, source.maximum_ohms),
            (0, 0) if current is None else (current.minimum_a, current.maximum_a),
        )
        if tuple(result.fault for result in entry.fault_results) != tuple(bounds):
            return False
        for result in entry.fault_results:
            low, high = bounds[result.fault]
            if (result.minimum_input_v, result.maximum_input_v) != (float(low), float(high)):
                return False
            if entry.status == "COMPLETE" and (
                low < Fraction(str(limits.minimum_input_v))
                or high > Fraction(str(limits.maximum_input_v))
            ):
                return False
        return True
    except (KeyError, OverflowError, ValueError):
        return False
