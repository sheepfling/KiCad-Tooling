"""Replay loaded DC and driving-resistance bounds from retained evidence."""

import math
from fractions import Fraction
from typing import TYPE_CHECKING

from .signal_divider_resistance_evidence import retained_divider_resistances
from .voltage_divider_math import divider_maximum_driving_resistance, loaded_divider_exact_range

if TYPE_CHECKING:
    from .signal_divider_models import SignalDividerCoverageEntry


def retained_dc_matches(entry: "SignalDividerCoverageEntry") -> bool:
    """Validate loaded voltage and maximum driving resistance results."""
    order = entry.dc_resistor_order
    resistances = retained_divider_resistances(entry, order, allow_ideal=True)
    if order is None or resistances is None:
        return False
    top, bottom = resistances
    tt, bt = (entry.maximum_tolerance_percent.get(key, 0) for key in order)
    source, current = entry.source_resistance, entry.input_current
    rlo, rhi = (0, 0) if source is None else (source.minimum_ohms, source.maximum_ohms)
    ilo, ihi = (0, 0) if current is None else (current.minimum_a, current.maximum_a)
    try:
        nominal = loaded_divider_exact_range(
            entry.source_minimum_v, entry.source_maximum_v, top, bottom, 0, 0, 0, 0
        )
        if (entry.calculated_input_minimum_v, entry.calculated_input_maximum_v) != tuple(
            float(value) for value in nominal
        ):
            return False
        tolerance = None
        if entry.maximum_tolerance_percent:
            tolerance = loaded_divider_exact_range(
                entry.source_minimum_v, entry.source_maximum_v, top, bottom, tt, bt, 0, 0
            )
            if (
                entry.calculated_tolerance_input_minimum_v,
                entry.calculated_tolerance_input_maximum_v,
            ) != tuple(float(value) for value in tolerance):
                return False
        if entry.status == "COMPLETE" and source is None and current is None:
            bounds = nominal if tolerance is None else tolerance
            if bounds[0] < Fraction(str(entry.target_input_minimum_v)) or bounds[1] > Fraction(
                str(entry.target_input_maximum_v)
            ):
                return False
        if entry.calculated_loaded_input_minimum_v is not None:
            low, high = loaded_divider_exact_range(
                entry.source_minimum_v,
                entry.source_maximum_v,
                top,
                bottom,
                tt,
                bt,
                ilo,
                ihi,
                rlo,
                rhi,
            )
            if not all(math.isfinite(float(value)) for value in (low, high)):
                return False
            if (
                entry.calculated_loaded_input_minimum_v,
                entry.calculated_loaded_input_maximum_v,
            ) != (float(low), float(high)):
                return False
            if entry.status == "COMPLETE" and (
                low < Fraction(str(entry.target_input_minimum_v))
                or high > Fraction(str(entry.target_input_maximum_v))
            ):
                return False
        if entry.calculated_driving_resistance_maximum_ohms is not None:
            if source is None or entry.driving_resistance is None:
                return False
            driving = divider_maximum_driving_resistance(top, bottom, tt, bt, rhi)
            if entry.calculated_driving_resistance_maximum_ohms != float(driving):
                return False
            if entry.status == "COMPLETE" and driving > Fraction(
                str(entry.driving_resistance.maximum_ohms)
            ):
                return False
        return True
    except (KeyError, OverflowError, ValueError):
        return False
