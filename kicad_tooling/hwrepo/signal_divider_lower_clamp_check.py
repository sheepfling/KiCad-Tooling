"""Evaluate the optional negative clamp screen on a mapped divider."""

from collections.abc import Mapping
from decimal import Decimal
from fractions import Fraction
from typing import TYPE_CHECKING

from .rating_utilization import finite_fraction_display
from .signal_divider_lower_clamp import divider_lower_clamp_current

if TYPE_CHECKING:
    from .signal_divider_models import SignalDividerRequirement


def evaluate_lower_clamp(
    requirement: "SignalDividerRequirement",
    nominal: Mapping[str, Decimal],
    tolerances: Mapping[str, float],
) -> tuple[float | None, str | None, bool]:
    clamp, source, current = (
        requirement.lower_clamp,
        requirement.source_resistance,
        requirement.input_current,
    )
    if clamp is None:
        return None, None, True
    if source is None:
        return None, None, False
    top, bottom = requirement.upper_resistor.reference, requirement.lower_resistor.reference
    try:
        bound = divider_lower_clamp_current(
            requirement.minimum_source_voltage_v,
            nominal[top],
            nominal[bottom],
            tolerances[top],
            tolerances[bottom],
            source.minimum_ohms,
            source.maximum_ohms,
            0 if current is None else current.maximum_a,
            clamp.clamp_below_reference_v,
        )
        display = finite_fraction_display(bound)
        issue = (
            "Negative-clamp injection exceeds authored DC current limit"
            if bound > Fraction(str(clamp.maximum_injection_a))
            else None
        )
        return display, issue, display is not None
    except (KeyError, ValueError, OverflowError):
        return None, None, False


def add_lower_clamp(
    requirement: "SignalDividerRequirement",
    nominal: Mapping[str, Decimal],
    tolerances: Mapping[str, float],
    issues: list[str],
) -> tuple[float | None, bool]:
    value, issue, valid = evaluate_lower_clamp(requirement, nominal, tolerances)
    if issue is not None:
        issues.append(issue)
    return value, valid
