"""Bounded lumped-RC model for a mapped power-good pull-up."""

from fractions import Fraction

from .power_sequence_high_voltage import power_good_minimum_high_v
from .power_sequence_models import PowerSequenceDependencyRequirement, PowerSequenceStageRequirement
from .power_sequence_resistance import power_good_resistance_bounds
from .rc_ratio_logarithm import rc_ratio_logarithm


def power_good_rise_issues(
    dependency: PowerSequenceDependencyRequirement, stage: PowerSequenceStageRequirement
) -> tuple[str, ...]:
    """Compare worst-case time to the reviewed receiver high threshold."""
    timing = dependency.rise_time
    receiver = dependency.receiver_voltage
    pullup = stage.power_good_pullup
    if timing is None or receiver is None or pullup is None or pullup.supply_voltage is None:
        return ()
    final_v = power_good_minimum_high_v(pullup)
    initial_v = Fraction(str(timing.initial_minimum_v))
    if pullup.sink_limits is not None:
        initial_v = min(initial_v, Fraction(str(pullup.sink_limits.low_minimum_v)))
    threshold_v = Fraction(str(receiver.high_required_v))
    basis = f"{timing.source} ({timing.conditions})"
    if pullup.high_leakage is not None:
        leakage = pullup.high_leakage
        basis += f"; high leakage source={leakage.source} ({leakage.conditions})"
    if final_v <= threshold_v:
        return (
            f"{dependency.id}: static supply cannot reach input high for finite RC rise; {basis}",
        )
    # Preserve the voltage differences before conversion to float, including
    # cases where the threshold is very close to the effective supply.
    ratio = (final_v - initial_v) / (final_v - threshold_v)
    scale = (
        power_good_resistance_bounds(pullup)[1]
        * Fraction(str(timing.maximum_capacitance_pf))
        / 1_000_000
    )
    rise_us = rc_ratio_logarithm(ratio, scale)
    if rise_us > Fraction(str(timing.maximum_rise_us)):
        return (
            (
                f"{dependency.id}: modeled rise {rise_us:g} us exceeds "
                f"{timing.maximum_rise_us:g} us; {basis}"
            ),
        )
    return ()
