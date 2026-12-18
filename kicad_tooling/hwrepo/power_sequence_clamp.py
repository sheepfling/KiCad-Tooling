"""Bound power-off injection through a reviewed pull-up and input clamp."""

from fractions import Fraction

from .power_sequence_bias_models import PowerGoodPullupRequirement
from .power_sequence_resistance import power_good_resistance_bounds
from .power_sequence_voltage_models import PowerGoodPowerOffLimits


def power_good_clamp_issues(
    pullup: PowerGoodPullupRequirement, limits: PowerGoodPowerOffLimits
) -> tuple[str, ...]:
    """Bound simultaneous pull-up and reviewed additional clamp injection."""
    clamp = limits.clamp_current
    if clamp is None:
        return ()
    voltage = max(
        Fraction(0), Fraction(str(limits.pullup_maximum_v)) - Fraction(str(clamp.clamp_minimum_v))
    )
    current_ma = voltage * 1000 / power_good_resistance_bounds(pullup)[0]
    load = limits.additional_source_load
    if load is not None:
        current_ma += Fraction(str(load.maximum_source_ma))
    if current_ma <= Fraction(str(clamp.allowable_injection_ma)):
        return ()
    load_basis = f"; additional source {load.source} ({load.conditions})" if load else ""
    return (
        (
            f"power-off clamp injection {current_ma} mA exceeds reviewed limit "
            f"{clamp.allowable_injection_ma:g} mA; {clamp.source} ({clamp.conditions}){load_basis}"
        ),
    )
