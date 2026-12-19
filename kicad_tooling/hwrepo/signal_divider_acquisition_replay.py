"""Validate retained acquisition calculations using the recorded resistance bounds."""

from typing import TYPE_CHECKING

from .signal_divider_acquisition import divider_required_acquisition_ns
from .voltage_divider_math import divider_maximum_driving_resistance

if TYPE_CHECKING:
    from .signal_divider_models import SignalDividerCoverageEntry


def retained_acquisition_matches(entry: "SignalDividerCoverageEntry") -> bool:
    """Recompute the symmetric Thevenin bound from the two retained resistors."""
    budget, source = entry.acquisition_budget, entry.source_resistance
    values, tolerances = entry.nominal_resistance_ohms, entry.maximum_tolerance_percent
    order = entry.acquisition_resistor_order
    if (
        budget is None
        or source is None
        or order is None
        or len(set(order)) != 2
        or set(order) != set(values)
        or set(values) != set(tolerances)
    ):
        return False
    first, second = order
    try:
        driving = divider_maximum_driving_resistance(
            values[first],
            values[second],
            tolerances[first],
            tolerances[second],
            source.maximum_ohms,
        )
        required = divider_required_acquisition_ns(driving, budget)
        return entry.calculated_acquisition_required_ns == float(required)
    except (OverflowError, ValueError):
        return False
