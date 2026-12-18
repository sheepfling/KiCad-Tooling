"""Bound a power-good falling transition with a reviewed resistive sink."""

import math
from fractions import Fraction

from .power_sequence_models import PowerSequenceDependencyRequirement, PowerSequenceStageRequirement
from .power_sequence_resistance import power_good_resistance_bounds


def power_good_fall_issues(
    dependency: PowerSequenceDependencyRequirement, stage: PowerSequenceStageRequirement
) -> tuple[str, ...]:
    """Screen both pull-up resistance endpoints with simultaneous source current."""
    timing, pullup = dependency.fall_time, stage.power_good_pullup
    if timing is None or pullup is None or pullup.supply_voltage is None:
        return ()
    supply = Fraction(str(pullup.supply_voltage.maximum_v))
    sink = Fraction(str(timing.maximum_sink_ohms))
    source = Fraction(str(timing.maximum_source_ua)) / 1_000_000
    initial = Fraction(str(timing.initial_maximum_v))
    threshold = Fraction(str(timing.low_required_v))
    basis = f"{timing.source} ({timing.conditions})"
    resistances = power_good_resistance_bounds(pullup)
    parallels = tuple(r * sink / (r + sink) for r in resistances)
    # Independent maxima conservatively bound all intermediate resistance values.
    final = max((supply / r + source) * p for r, p in zip(resistances, parallels, strict=True))
    if final >= threshold:
        return (f"{dependency.id}: sink cannot reach low threshold for finite RC fall; {basis}",)
    ratio = (initial - final) / (threshold - final)
    increment = ratio - 1
    if increment <= 1:
        logarithm = math.log1p(float(increment))
    else:
        logarithm = math.log(ratio.numerator) - math.log(ratio.denominator)
    duration = max(parallels) * Fraction(str(timing.maximum_capacitance_pf)) / 1_000_000
    try:
        fall_us = float(duration * Fraction.from_float(logarithm))
    except OverflowError:
        fall_us = math.inf
    if not math.isfinite(fall_us) or fall_us > timing.maximum_fall_us:
        return (
            (
                f"{dependency.id}: modeled fall {fall_us:g} us exceeds "
                f"{timing.maximum_fall_us:g} us; {basis}"
            ),
        )
    return ()
