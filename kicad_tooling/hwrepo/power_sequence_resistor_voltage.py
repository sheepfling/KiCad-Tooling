"""Bound continuous working voltage across a power-good pull-up."""

from fractions import Fraction

from .power_sequence_bias_models import PowerGoodPullupRequirement
from .power_sequence_resistor_stress import power_good_asserted_voltage_v


def power_good_resistor_voltage_issues(pullup: PowerGoodPullupRequirement) -> tuple[str, ...]:
    """Compare worst-case asserted voltage to the reviewed working allowance."""
    limit, supply, sink = pullup.resistor_voltage_limit, pullup.supply_voltage, pullup.sink_limits
    if limit is None or supply is None or sink is None:
        return ()
    voltage = power_good_asserted_voltage_v(pullup)
    allowance = Fraction(str(limit.allowable_v)) * Fraction(str(limit.maximum_utilization_fraction))
    if voltage <= allowance:
        return ()
    return (
        (
            f"{pullup.reference} asserted-state voltage {voltage} V exceeds reviewed working "
            f"allowance {allowance} V; {limit.source} ({limit.conditions})"
        ),
    )
