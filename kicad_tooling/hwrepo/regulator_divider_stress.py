"""Evaluate optional reviewed stress limits for a mapped feedback divider."""

import math
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction

from .regulator_divider_current import feedback_branch_current_ranges
from .regulator_divider_power import feedback_resistor_power_maxima
from .regulator_divider_voltage import feedback_resistor_voltage_maxima
from .regulator_feedback_models import RegulatorFeedbackRequirement


@dataclass(frozen=True, slots=True)
class RegulatorStressResult:
    power: tuple[float, float] | None
    voltage: tuple[float, float] | None
    current: tuple[float, float, float, float] | None
    issues: tuple[str, ...]


def evaluate_regulator_stress(
    requirement: RegulatorFeedbackRequirement, upper: Decimal, lower: Decimal
) -> RegulatorStressResult:
    """Calculate optional stress bounds from one validated requirement."""
    fb = requirement.feedback_input_current
    args = (
        requirement.minimum_feedback_reference_voltage_v,
        requirement.maximum_feedback_reference_voltage_v,
        upper,
        lower,
        requirement.upper_resistor.tolerance_percent or 0,
        requirement.lower_resistor.tolerance_percent or 0,
        fb.minimum_a if fb else 0,
        fb.maximum_a if fb else 0,
    )
    power = voltage = current = None
    issues: list[str] = []
    references = (requirement.upper_resistor.reference, requirement.lower_resistor.reference)
    if (limits := requirement.power_limits) is not None:
        exact_power = feedback_resistor_power_maxima(*args)
        power = (float(exact_power[0]), float(exact_power[1]))
        if not all(math.isfinite(value) and value > 0 for value in power):
            raise ValueError("Unsupported feedback power")
        for ref, value, allowance in zip(
            references,
            exact_power,
            (limits.upper_allowable_w, limits.lower_allowable_w),
            strict=True,
        ):
            if value > Fraction(str(allowance)) * Fraction(
                str(limits.maximum_utilization_fraction)
            ):
                issues.append(
                    f"{ref} dissipation exceeds authored target {allowance:g} W × {limits.maximum_utilization_fraction:g}"
                )
    if (voltage_limits := requirement.voltage_limits) is not None:
        exact_voltage = feedback_resistor_voltage_maxima(*args)
        voltage = (float(exact_voltage[0]), float(exact_voltage[1]))
        if not all(math.isfinite(value) and value >= 0 for value in voltage):
            raise ValueError("Unsupported feedback voltage stress")
        for ref, value, allowance in zip(
            references,
            exact_voltage,
            (voltage_limits.upper_allowable_v, voltage_limits.lower_allowable_v),
            strict=True,
        ):
            if value > Fraction(str(allowance)) * Fraction(
                str(voltage_limits.maximum_utilization_fraction)
            ):
                issues.append(
                    f"{ref} working voltage exceeds authored target {allowance:g} V × {voltage_limits.maximum_utilization_fraction:g}"
                )
    if (current_limits := requirement.current_limits) is not None:
        exact_current = feedback_branch_current_ranges(*args)
        current = (
            float(exact_current[0]),
            float(exact_current[1]),
            float(exact_current[2]),
            float(exact_current[3]),
        )
        if not all(math.isfinite(value) for value in current):
            raise ValueError("Unsupported feedback branch current")
        for ref, low, high, minimum, maximum in (
            (
                references[0],
                *exact_current[:2],
                current_limits.upper_minimum_a,
                current_limits.upper_maximum_a,
            ),
            (
                references[1],
                *exact_current[2:],
                current_limits.lower_minimum_a,
                current_limits.lower_maximum_a,
            ),
        ):
            if low < Fraction(str(minimum)) or high > Fraction(str(maximum)):
                issues.append(
                    f"{ref} branch current exceeds authored target {minimum:g}–{maximum:g} A"
                )
    return RegulatorStressResult(power, voltage, current, tuple(issues))
