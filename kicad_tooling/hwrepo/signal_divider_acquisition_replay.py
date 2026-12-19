"""Validate retained acquisition calculations using the recorded resistance bounds."""

from fractions import Fraction
from typing import TYPE_CHECKING

from .signal_divider_acquisition import divider_required_acquisition_ns
from .signal_divider_resistance_evidence import retained_divider_resistances
from .voltage_divider_math import divider_maximum_driving_resistance

if TYPE_CHECKING:
    from .signal_divider_models import SignalDividerCoverageEntry


def retained_acquisition_ns(entry: "SignalDividerCoverageEntry") -> Fraction | None:
    """Recompute the Thevenin acquisition bound from retained decimal evidence."""
    budget, source = entry.acquisition_budget, entry.source_resistance
    order = entry.acquisition_resistor_order
    resistances = retained_divider_resistances(entry, order)
    if budget is None or source is None or order is None or resistances is None:
        return None
    first, second = order
    tolerances = entry.maximum_tolerance_percent
    try:
        driving = divider_maximum_driving_resistance(
            resistances[0],
            resistances[1],
            tolerances[first],
            tolerances[second],
            source.maximum_ohms,
        )
        return divider_required_acquisition_ns(driving, budget)
    except (OverflowError, ValueError):
        return None


def retained_acquisition_matches(entry: "SignalDividerCoverageEntry") -> bool:
    """Check the displayed result and the exact inclusive pass boundary."""
    required = retained_acquisition_ns(entry)
    budget = entry.acquisition_budget
    try:
        return (
            required is not None
            and budget is not None
            and entry.calculated_acquisition_required_ns == float(required)
            and (
                entry.status != "COMPLETE"
                or required <= Fraction(str(budget.available_acquisition_ns))
            )
        )
    except OverflowError:
        return False
