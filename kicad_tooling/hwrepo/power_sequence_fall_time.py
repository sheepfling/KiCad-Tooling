"""Bound a power-good falling transition with a reviewed resistive sink."""

from fractions import Fraction

from .power_sequence_high_voltage import power_good_maximum_high_v
from .power_sequence_models import PowerSequenceDependencyRequirement, PowerSequenceStageRequirement
from .power_sequence_resistance import power_good_resistance_bounds
from .rc_ratio_logarithm import rc_ratio_logarithm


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
    if pullup.high_source_load is not None:
        # Released-state injection may persist until the output has fallen.
        source += Fraction(str(pullup.high_source_load.maximum_source_ua)) / 1_000_000
    if pullup.low_source_load is not None:
        # Independent reviewed asserted-state injection may persist during the fall.
        source += Fraction(str(pullup.low_source_load.maximum_source_ma)) / 1000
    # A released net may start at its maximum static high, including injection.
    initial = max(Fraction(str(timing.initial_maximum_v)), power_good_maximum_high_v(pullup))
    threshold = Fraction(str(timing.low_required_v))
    basis = f"{timing.source} ({timing.conditions})"
    resistances = power_good_resistance_bounds(pullup)
    parallels = tuple(r * sink / (r + sink) for r in resistances)
    # Independent maxima conservatively bound all intermediate resistance values.
    final = max((supply / r + source) * p for r, p in zip(resistances, parallels, strict=True))
    if final >= threshold:
        return (f"{dependency.id}: sink cannot reach low threshold for finite RC fall; {basis}",)
    ratio = (initial - final) / (threshold - final)
    duration = max(parallels) * Fraction(str(timing.maximum_capacitance_pf)) / 1_000_000
    fall_us = rc_ratio_logarithm(ratio, duration)
    if fall_us > Fraction(str(timing.maximum_fall_us)):
        return (
            (
                f"{dependency.id}: modeled fall {fall_us:g} us exceeds "
                f"{timing.maximum_fall_us:g} us; {basis}"
            ),
        )
    return ()
