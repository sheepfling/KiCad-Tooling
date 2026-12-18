"""Voltage across a power-good pull-up over reviewed asserted-state bounds."""

from fractions import Fraction

from .power_sequence_bias_models import PowerGoodPullupRequirement


def power_good_asserted_voltage_v(pullup: PowerGoodPullupRequirement) -> Fraction:
    """Return the largest absolute difference between supply and output bounds."""
    supply, sink = pullup.supply_voltage, pullup.sink_limits
    if supply is None or sink is None:
        raise ValueError("Power-good resistor stress requires supply and sink bounds")
    return max(
        abs(Fraction(str(supply.maximum_v)) - Fraction(str(sink.low_minimum_v))),
        abs(Fraction(str(supply.minimum_v)) - Fraction(str(sink.low_maximum_v))),
    )
