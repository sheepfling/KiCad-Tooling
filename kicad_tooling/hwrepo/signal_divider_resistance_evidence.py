"""Validate the retained decimal resistance values used in divider calculations."""

from decimal import Decimal, DecimalException
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .signal_divider_models import SignalDividerCoverageEntry


def retained_divider_resistances(
    entry: "SignalDividerCoverageEntry", order: tuple[str, str] | None, *, allow_ideal: bool = False
) -> tuple[Decimal, Decimal] | None:
    """Return ordered exact values when the retained evidence is consistent."""
    values = entry.nominal_resistance_ohms
    if (
        order is None
        or len(set(order)) != 2
        or set(order) != set(values)
        or (
            set(values) != set(entry.maximum_tolerance_percent)
            and not (allow_ideal and not entry.maximum_tolerance_percent)
        )
        or set(values) != set(entry.nominal_resistance_decimal_ohms)
    ):
        return None
    try:
        exact = {
            key: Decimal(value) for key, value in entry.nominal_resistance_decimal_ohms.items()
        }
        if any(
            not value.is_finite() or value <= 0 or float(value) != values[key]
            for key, value in exact.items()
        ):
            return None
        return exact[order[0]], exact[order[1]]
    except (DecimalException, OverflowError, ValueError):
        return None
