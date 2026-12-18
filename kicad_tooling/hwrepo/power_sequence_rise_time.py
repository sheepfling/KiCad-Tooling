"""Bounded lumped-RC model for a mapped power-good pull-up."""

import math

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
    final_v = supply.minimum_v - supply.maximum_drop_v
    initial_v = timing.initial_minimum_v
    threshold_v = receiver.high_required_v
    basis = f"{timing.source} ({timing.conditions})"
    if final_v <= threshold_v:
        return (
            f"{dependency.id}: static supply cannot reach input high for finite RC rise; {basis}",
        )
    ratio = (threshold_v - initial_v) / (final_v - initial_v)
    if ratio >= 1:
        return (f"{dependency.id}: input high is unreachable in the RC model; {basis}",)
    rise_us = -pullup.maximum_ohms * timing.maximum_capacitance_pf * 1e-6 * math.log1p(-ratio)
    if not math.isfinite(rise_us) or rise_us > timing.maximum_rise_us:
        return (
            (
                f"{dependency.id}: modeled rise {rise_us:g} us exceeds "
                f"{timing.maximum_rise_us:g} us; {basis}"
            ),
        )
    return ()
