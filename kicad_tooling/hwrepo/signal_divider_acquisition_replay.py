"""Validate retained acquisition calculations using the recorded resistance bounds."""

from decimal import Decimal, DecimalException
from fractions import Fraction
from typing import TYPE_CHECKING

from .signal_divider_acquisition import divider_required_acquisition_ns
from .voltage_divider_math import divider_maximum_driving_resistance

if TYPE_CHECKING:
    from .signal_divider_models import SignalDividerCoverageEntry


def retained_acquisition_ns(entry: "SignalDividerCoverageEntry") -> Fraction | None:
    """Recompute the Thevenin acquisition bound from retained decimal evidence."""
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
        or set(values) != set(entry.nominal_resistance_decimal_ohms)
    ):
        return None
    first, second = order
    try:
        exact = {
            key: Decimal(value) for key, value in entry.nominal_resistance_decimal_ohms.items()
        }
        if any(
            not value.is_finite() or value <= 0 or float(value) != values[key]
            for key, value in exact.items()
        ):
            return None
        driving = divider_maximum_driving_resistance(
            exact[first],
            exact[second],
            tolerances[first],
            tolerances[second],
            source.maximum_ohms,
        )
        return divider_required_acquisition_ns(driving, budget)
    except (DecimalException, OverflowError, ValueError):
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
