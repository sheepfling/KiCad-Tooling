"""Bound continuous resistor power while a power-good output is asserted."""

from fractions import Fraction

from .power_sequence_bias_models import PowerGoodPullupRequirement
from .power_sequence_resistance import power_good_resistance_bounds
from .power_sequence_resistor_stress import power_good_asserted_voltage_v


def power_good_resistor_power_issues(pullup: PowerGoodPullupRequirement) -> tuple[str, ...]:
    """Compare worst-case asserted-state dissipation to the reviewed allowance."""
    limit, supply, sink = pullup.resistor_power_limit, pullup.supply_voltage, pullup.sink_limits
    if limit is None or supply is None or sink is None:
        return ()
    voltage = power_good_asserted_voltage_v(pullup)
    power = voltage**2 / power_good_resistance_bounds(pullup)[0]
    allowance = Fraction(str(limit.allowable_w)) * Fraction(str(limit.maximum_utilization_fraction))
    if power <= allowance:
        return ()
    return (
        (
            f"{pullup.reference} asserted-state dissipation {power} W exceeds reviewed allowance "
            f"{allowance} W; {limit.source} ({limit.conditions})"
        ),
    )
