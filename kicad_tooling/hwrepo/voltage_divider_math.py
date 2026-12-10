"""Shared voltage-divider calculations for mapped circuit checks."""

from __future__ import annotations

import math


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


def divider_tolerance_voltage_range(
    source_minimum_v: float,
    source_maximum_v: float,
    top_resistance_ohms: float,
    bottom_resistance_ohms: float,
    top_tolerance_percent: float,
    bottom_tolerance_percent: float,
) -> tuple[float, float]:
    """Return the conservative output interval for bounded, independent resistor tolerance."""
    minimum_fraction, maximum_fraction = divider_tap_fraction_range(
        top_resistance_ohms,
        bottom_resistance_ohms,
        top_tolerance_percent,
        bottom_tolerance_percent,
    )
    if (
        not math.isfinite(source_minimum_v)
        or not math.isfinite(source_maximum_v)
        or source_minimum_v < 0
        or source_maximum_v < source_minimum_v
    ):
        raise ValueError("Divider source voltage range must be non-negative and ordered")
    minimum = source_minimum_v * minimum_fraction
    maximum = source_maximum_v * maximum_fraction
    if not math.isfinite(minimum) or not math.isfinite(maximum):
        raise ValueError("Divider tolerance voltage range exceeds the supported numeric range")
    return minimum, maximum


def divider_feedback_output_voltage_range(
    reference_minimum_v: float,
    reference_maximum_v: float,
    upper_resistance_ohms: float,
    lower_resistance_ohms: float,
    upper_tolerance_percent: float,
    lower_tolerance_percent: float,
) -> tuple[float, float]:
    """Return adjustable-regulator output bounds for independent divider tolerances."""
    if (
        not math.isfinite(reference_minimum_v)
        or not math.isfinite(reference_maximum_v)
        or reference_minimum_v <= 0
        or reference_maximum_v < reference_minimum_v
    ):
        raise ValueError("Feedback reference voltage range must be positive and ordered")
    minimum_fraction, maximum_fraction = divider_tap_fraction_range(
        upper_resistance_ohms,
        lower_resistance_ohms,
        upper_tolerance_percent,
        lower_tolerance_percent,
    )
    minimum = reference_minimum_v / maximum_fraction
    maximum = reference_maximum_v / minimum_fraction
    if not math.isfinite(minimum) or not math.isfinite(maximum):
        raise ValueError("Feedback output range exceeds the supported numeric range")
    return minimum, maximum


def resistor_worst_case_range(
    nominal_resistance_ohms: float,
    tolerance_percent: float,
    maximum_absolute_temperature_coefficient_ppm_per_c: float,
    minimum_resistor_temperature_c: float,
    maximum_resistor_temperature_c: float,
    reference_temperature_c: float,
) -> tuple[float, float]:
    """Return independent tolerance and linear-TCR bounds for one resistor."""
    values = (
        nominal_resistance_ohms,
        tolerance_percent,
        maximum_absolute_temperature_coefficient_ppm_per_c,
        minimum_resistor_temperature_c,
        maximum_resistor_temperature_c,
        reference_temperature_c,
    )
    if any(not math.isfinite(value) for value in values):
        raise ValueError("Resistor corner inputs must be finite")
    if nominal_resistance_ohms <= 0:
        raise ValueError("Nominal resistor value must be positive")
    if not 0 <= tolerance_percent < 100:
        raise ValueError("Resistor tolerance must be between 0% and 100%")
    if maximum_absolute_temperature_coefficient_ppm_per_c < 0:
        raise ValueError("Maximum resistor TCR cannot be negative")
    if minimum_resistor_temperature_c > maximum_resistor_temperature_c:
        raise ValueError("Resistor temperature range is reversed")

    maximum_delta_c = max(
        abs(minimum_resistor_temperature_c - reference_temperature_c),
        abs(maximum_resistor_temperature_c - reference_temperature_c),
    )
    tcr_fraction = maximum_absolute_temperature_coefficient_ppm_per_c * maximum_delta_c / 1_000_000
    tolerance_fraction = tolerance_percent / 100
    if not math.isfinite(tcr_fraction) or tcr_fraction >= 1:
        raise ValueError("Resistor TCR permits non-positive resistance")

    minimum = nominal_resistance_ohms * (1 - tolerance_fraction) * (1 - tcr_fraction)
    maximum = nominal_resistance_ohms * (1 + tolerance_fraction) * (1 + tcr_fraction)
    if not math.isfinite(minimum) or not math.isfinite(maximum) or minimum <= 0:
        raise ValueError("Resistor worst-case range exceeds the supported numeric range")
    return minimum, maximum


def divider_feedback_output_temperature_range(
    reference_minimum_v: float,
    reference_maximum_v: float,
    upper_resistance_minimum_ohms: float,
    upper_resistance_maximum_ohms: float,
    lower_resistance_minimum_ohms: float,
    lower_resistance_maximum_ohms: float,
) -> tuple[float, float]:
    """Return output bounds from independent worst-case resistor operating corners."""
    values = (
        reference_minimum_v,
        reference_maximum_v,
        upper_resistance_minimum_ohms,
        upper_resistance_maximum_ohms,
        lower_resistance_minimum_ohms,
        lower_resistance_maximum_ohms,
    )
    if any(not math.isfinite(value) for value in values):
        raise ValueError("Feedback resistor corner inputs must be finite")
    if reference_minimum_v <= 0 or reference_maximum_v < reference_minimum_v:
        raise ValueError("Feedback reference voltage range must be positive and ordered")
    if (
        upper_resistance_minimum_ohms <= 0
        or upper_resistance_maximum_ohms < upper_resistance_minimum_ohms
        or lower_resistance_minimum_ohms <= 0
        or lower_resistance_maximum_ohms < lower_resistance_minimum_ohms
    ):
        raise ValueError("Feedback resistor corner ranges must be positive and ordered")

    minimum_fraction = divider_tap_fraction(
        upper_resistance_minimum_ohms,
        lower_resistance_maximum_ohms,
    )
    maximum_fraction = divider_tap_fraction(
        upper_resistance_maximum_ohms,
        lower_resistance_minimum_ohms,
    )
    minimum = reference_minimum_v * (1 / minimum_fraction)
    maximum = reference_maximum_v * (1 / maximum_fraction)
    if not math.isfinite(minimum) or not math.isfinite(maximum):
        raise ValueError("Feedback temperature-adjusted output range is not finite")
    return minimum, maximum


def divider_tap_fraction_range(
    top_resistance_ohms: float,
    bottom_resistance_ohms: float,
    top_tolerance_percent: float,
    bottom_tolerance_percent: float,
) -> tuple[float, float]:
    """Return the minimum and maximum tap fraction for independent resistor tolerances."""
    values = (
        top_resistance_ohms,
        bottom_resistance_ohms,
        top_tolerance_percent,
        bottom_tolerance_percent,
    )
    if any(not math.isfinite(value) for value in values):
        raise ValueError("Divider resistance and tolerance values must be finite")
    if top_resistance_ohms <= 0 or bottom_resistance_ohms <= 0:
        raise ValueError("Divider resistances must be positive")
    if not 0 < top_tolerance_percent < 100 or not 0 < bottom_tolerance_percent < 100:
        raise ValueError("Divider resistor tolerances must be between 0% and 100%")

    top_tolerance = top_tolerance_percent / 100
    bottom_tolerance = bottom_tolerance_percent / 100
    top_minimum = top_resistance_ohms * (1 - top_tolerance)
    top_maximum = top_resistance_ohms * (1 + top_tolerance)
    bottom_minimum = bottom_resistance_ohms * (1 - bottom_tolerance)
    bottom_maximum = bottom_resistance_ohms * (1 + bottom_tolerance)
    minimum_fraction = divider_tap_fraction(top_maximum, bottom_minimum)
    maximum_fraction = divider_tap_fraction(top_minimum, bottom_maximum)
    return minimum_fraction, maximum_fraction
