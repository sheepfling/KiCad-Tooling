"""Shared voltage-divider calculations for mapped circuit checks."""

from __future__ import annotations

import math
from decimal import Decimal
from fractions import Fraction
from itertools import product


def feedback_exact_voltage_range(
    reference_minimum_v: float,
    reference_maximum_v: float,
    upper_ohms: float | Decimal,
    lower_ohms: float | Decimal,
    upper_percent: float = 0,
    lower_percent: float = 0,
    current_minimum_a: float = 0,
    current_maximum_a: float = 0,
) -> tuple[Fraction, Fraction]:
    """Compute exact bounds from authored decimal values."""
    values = (reference_minimum_v, reference_maximum_v, upper_ohms, lower_ohms)
    if any(not math.isfinite(value) or value <= 0 for value in values):
        raise ValueError("Feedback voltage and resistance values must be finite and positive")
    if reference_minimum_v > reference_maximum_v or not (
        0 <= upper_percent < 100 and 0 <= lower_percent < 100
    ):
        raise ValueError("Invalid feedback reference range or resistor tolerance")
    if (
        not math.isfinite(current_minimum_a)
        or not math.isfinite(current_maximum_a)
        or current_minimum_a > current_maximum_a
    ):
        raise ValueError("Invalid signed feedback input current range")
    low, high, upper, lower, ut, lt = (
        Fraction(str(value)) for value in (*values, upper_percent, lower_percent)
    )
    currents = (Fraction(str(current_minimum_a)), Fraction(str(current_maximum_a)))
    upper_bounds = (upper * (1 - ut / 100), upper * (1 + ut / 100))
    lower_bounds = (lower * (1 - lt / 100), lower * (1 + lt / 100))
    corners = [
        ref * (1 + top / bottom) + current * top
        for ref, top, bottom, current in product((low, high), upper_bounds, lower_bounds, currents)
    ]
    return min(corners), max(corners)


def divider_tap_fraction(top_resistance_ohms: float, bottom_resistance_ohms: float) -> float:
    """Return Vtap/Vsource for a positive, unloaded two-resistor divider."""
    values = (top_resistance_ohms, bottom_resistance_ohms)
    if any(not math.isfinite(value) or value <= 0 for value in values):
        raise ValueError("Divider resistances must be finite positive values")
    try:
        total = math.fsum(values)
    except OverflowError as exc:
        raise ValueError("Divider resistance sum exceeds the supported numeric range") from exc
    if not math.isfinite(total) or total <= 0:
        raise ValueError("Divider resistance sum exceeds the supported numeric range")
    fraction = bottom_resistance_ohms / total
    if not math.isfinite(fraction) or not 0 < fraction < 1:
        raise ValueError("Divider ratio exceeds the supported numeric range")
    return fraction


def loaded_divider_exact_range(
    source_minimum_v: float,
    source_maximum_v: float,
    top_ohms: float | Decimal,
    bottom_ohms: float | Decimal,
    top_percent: float,
    bottom_percent: float,
    current_minimum_a: float,
    current_maximum_a: float,
    source_minimum_ohms: float = 0,
    source_maximum_ohms: float = 0,
) -> tuple[Fraction, Fraction]:
    """Bound a divider with signed receiver current and series source resistance."""
    values = (
        source_minimum_v,
        source_maximum_v,
        top_ohms,
        bottom_ohms,
        top_percent,
        bottom_percent,
        current_minimum_a,
        current_maximum_a,
        source_minimum_ohms,
        source_maximum_ohms,
    )
    if not all(math.isfinite(value) for value in values):
        raise ValueError("Loaded divider inputs must be finite")
    if not (
        0 <= source_minimum_v <= source_maximum_v
        and top_ohms > 0
        and bottom_ohms > 0
        and 0 <= top_percent < 100
        and 0 <= bottom_percent < 100
        and current_minimum_a <= current_maximum_a
        and 0 <= source_minimum_ohms <= source_maximum_ohms
    ):
        raise ValueError("Invalid loaded divider bounds")
    lo, hi, top, bottom, tt, bt, imin, imax, rs_min, rs_max = (
        Fraction(str(value)) for value in values
    )
    corners = [
        (source * rb - current * (top_bound + rs) * rb) / (top_bound + rs + rb)
        for source, top_bound, rs, rb, current in product(
            (lo, hi),
            (top * (1 - tt / 100), top * (1 + tt / 100)),
            (rs_min, rs_max),
            (bottom * (1 - bt / 100), bottom * (1 + bt / 100)),
            (imin, imax),
        )
    ]
    return min(corners), max(corners)


def divider_maximum_driving_resistance(
    top_ohms: float | Decimal,
    bottom_ohms: float | Decimal,
    top_percent: float,
    bottom_percent: float,
    source_maximum_ohms: float,
) -> Fraction:
    """Maximum Thevenin resistance for independent positive resistance bounds."""
    values = (top_ohms, bottom_ohms, top_percent, bottom_percent, source_maximum_ohms)
    if not all(math.isfinite(value) for value in values):
        raise ValueError("Driving resistance inputs must be finite")
    if not (
        top_ohms > 0
        and bottom_ohms > 0
        and 0 <= top_percent < 100
        and 0 <= bottom_percent < 100
        and source_maximum_ohms >= 0
    ):
        raise ValueError("Invalid driving resistance bounds")
    top, bottom, tt, bt, source = (Fraction(str(value)) for value in values)
    upper = source + top * (1 + tt / 100)
    lower = bottom * (1 + bt / 100)
    return upper * lower / (upper + lower)


def divider_acquisition_required_ns(
    driving_ohms: Fraction,
    switch_ohms: float,
    capacitance_pf: float,
    time_constants: float | Fraction,
) -> Fraction:
    """Bound a single pole acquisition time in ns using reviewed parameters."""
    values = (switch_ohms, capacitance_pf, time_constants)
    if not all(math.isfinite(value) for value in values) or not (
        driving_ohms > 0 and switch_ohms >= 0 and capacitance_pf > 0 and time_constants > 0
    ):
        raise ValueError("Invalid acquisition model parameters")
    switch, capacitance, constants = (Fraction(str(value)) for value in values)
    return (driving_ohms + switch) * capacitance * constants / 1000


def divider_tolerance_voltage_range(
    source_minimum_v: float,
    source_maximum_v: float,
    top_resistance_ohms: float,
    bottom_resistance_ohms: float,
    top_tolerance_percent: float,
    bottom_tolerance_percent: float,
) -> tuple[float, float]:
    """Return the conservative output interval for bounded, independent resistor tolerance."""
    values = (
        source_minimum_v,
        source_maximum_v,
        top_resistance_ohms,
        bottom_resistance_ohms,
        top_tolerance_percent,
        bottom_tolerance_percent,
    )
    if any(not math.isfinite(value) for value in values):
        raise ValueError("Divider voltage, resistance, and tolerance values must be finite")
    if source_minimum_v < 0 or source_maximum_v < source_minimum_v:
        raise ValueError("Divider source voltage range must be non-negative and ordered")
    if top_resistance_ohms <= 0 or bottom_resistance_ohms <= 0:
        raise ValueError("Divider resistances must be positive")
    if not 0 < top_tolerance_percent < 100 or not 0 < bottom_tolerance_percent < 100:
        raise ValueError("Divider resistor tolerances must be between 0% and 100%")

    minimum, maximum = loaded_divider_exact_range(
        source_minimum_v,
        source_maximum_v,
        top_resistance_ohms,
        bottom_resistance_ohms,
        top_tolerance_percent,
        bottom_tolerance_percent,
        0,
        0,
    )
    try:
        bounds = float(minimum), float(maximum)
    except OverflowError as exc:
        raise ValueError(
            "Divider tolerance voltage range exceeds the supported numeric range"
        ) from exc
    if not all(math.isfinite(value) for value in bounds):
        raise ValueError("Divider tolerance voltage range exceeds the supported numeric range")
    return bounds


def feedback_tolerance_voltage_range(
    reference_minimum_v: float,
    reference_maximum_v: float,
    upper_ohms: float,
    lower_ohms: float,
    upper_percent: float,
    lower_percent: float,
) -> tuple[float, float]:
    """Bound Vref * (1 + Rupper/Rlower) for independent resistor tolerances."""
    minimum, maximum = feedback_exact_voltage_range(
        reference_minimum_v,
        reference_maximum_v,
        upper_ohms,
        lower_ohms,
        upper_percent,
        lower_percent,
    )
    return float(minimum), float(maximum)
