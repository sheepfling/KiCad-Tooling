"""Replay mapped resistor stress bounds from retained source evidence."""

import math
from fractions import Fraction
from typing import TYPE_CHECKING

from .signal_divider_power import divider_loaded_power_maxima
from .signal_divider_resistance_evidence import retained_divider_resistances
from .signal_divider_voltage import divider_resistor_voltage_maxima

if TYPE_CHECKING:
    from .signal_divider_models import SignalDividerCoverageEntry


def retained_stress_matches(entry: "SignalDividerCoverageEntry") -> bool:
    """Validate displayed stress bounds and exact limits for complete reports."""
    order, source, current = (
        entry.stress_resistor_order,
        entry.source_resistance,
        entry.input_current,
    )
    resistances = retained_divider_resistances(entry, order)
    if order is None or source is None or resistances is None:
        return False
    top, bottom = resistances
    tt, bt = (entry.maximum_tolerance_percent[key] for key in order)
    vlo, vhi = entry.source_minimum_v, entry.source_maximum_v
    rlo, rhi = source.minimum_ohms, source.maximum_ohms
    ilo, ihi = (0, 0) if current is None else (current.minimum_a, current.maximum_a)
    try:
        if entry.power_limits is not None:
            limits = entry.power_limits
            upper, lower = divider_loaded_power_maxima(
                vhi, top, bottom, tt, bt, rlo, rhi, ilo, ihi, source_minimum_v=vlo
            )
            if not all(math.isfinite(float(value)) for value in (upper, lower)):
                return False
            if (entry.calculated_upper_power_maximum_w, entry.calculated_lower_power_maximum_w) != (
                float(upper),
                float(lower),
            ):
                return False
            if entry.status == "COMPLETE" and any(
                value
                > Fraction(str(allowance)) * Fraction(str(limits.maximum_utilization_fraction))
                for value, allowance in (
                    (upper, limits.upper_allowable_w),
                    (lower, limits.lower_allowable_w),
                )
            ):
                return False
        elif entry.calculated_upper_power_maximum_w is not None:
            return False
        if entry.voltage_limits is not None:
            voltage_limits = entry.voltage_limits
            upper, lower = divider_resistor_voltage_maxima(
                (vlo, vhi), top, bottom, tt, bt, (rlo, rhi), (ilo, ihi)
            )
            if not all(math.isfinite(float(value)) for value in (upper, lower)):
                return False
            if (
                entry.calculated_upper_voltage_maximum_v,
                entry.calculated_lower_voltage_maximum_v,
            ) != (float(upper), float(lower)):
                return False
            if entry.status == "COMPLETE" and any(
                value
                > Fraction(str(allowance))
                * Fraction(str(voltage_limits.maximum_utilization_fraction))
                for value, allowance in (
                    (upper, voltage_limits.upper_allowable_v),
                    (lower, voltage_limits.lower_allowable_v),
                )
            ):
                return False
        elif entry.calculated_upper_voltage_maximum_v is not None:
            return False
        return True
    except (KeyError, OverflowError, ValueError, ZeroDivisionError):
        return False
