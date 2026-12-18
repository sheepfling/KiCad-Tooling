"""Bounded lumped-RC model for a mapped power-good pull-up."""

import math
from fractions import Fraction

from .power_sequence_models import PowerSequenceDependencyRequirement, PowerSequenceStageRequirement


def power_good_rise_issues(
    dependency: PowerSequenceDependencyRequirement, stage: PowerSequenceStageRequirement
) -> tuple[str, ...]:
    """Compare worst-case time to the reviewed receiver high threshold."""
    timing = dependency.rise_time
    receiver = dependency.receiver_voltage
    pullup = stage.power_good_pullup
    if timing is None or receiver is None or pullup is None or pullup.supply_voltage is None:
        return ()
    supply = pullup.supply_voltage
    final_v = Fraction(str(supply.minimum_v)) - Fraction(str(supply.maximum_drop_v))
    initial_v = Fraction(str(timing.initial_minimum_v))
    threshold_v = Fraction(str(receiver.high_required_v))
    basis = f"{timing.source} ({timing.conditions})"
    if final_v <= threshold_v:
        return (
            f"{dependency.id}: static supply cannot reach input high for finite RC rise; {basis}",
        )
    # Preserve the voltage differences before conversion to float, including
    # cases where the threshold is very close to the effective supply.
    remaining = (final_v - threshold_v) / (final_v - initial_v)
    if remaining >= Fraction(1, 2):
        logarithm = -math.log1p(-float(1 - remaining))
    else:
        logarithm = math.log(remaining.denominator) - math.log(remaining.numerator)
    scale = (
        Fraction(str(pullup.maximum_ohms))
        * Fraction(str(timing.maximum_capacitance_pf))
        / 1_000_000
    )
    try:
        rise_us = float(scale * Fraction.from_float(logarithm))
    except OverflowError:
        rise_us = math.inf
    if not math.isfinite(rise_us) or rise_us > timing.maximum_rise_us:
        return (
            (
                f"{dependency.id}: modeled rise {rise_us:g} us exceeds "
                f"{timing.maximum_rise_us:g} us; {basis}"
            ),
        )
    return ()
