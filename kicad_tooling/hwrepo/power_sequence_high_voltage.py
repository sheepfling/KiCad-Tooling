"""Conservative released power-good voltage with a bounded DC sink load."""

from fractions import Fraction

from .power_sequence_bias_models import PowerGoodPullupRequirement


def power_good_minimum_high_v(pullup: PowerGoodPullupRequirement) -> Fraction:
    """Return the minimum effective supply less worst-case resistor drop."""
    supply = pullup.supply_voltage
    if supply is None:
        raise ValueError("Power-good high voltage requires supply bounds")
    voltage = Fraction(str(supply.minimum_v)) - Fraction(str(supply.maximum_drop_v))
    if pullup.high_leakage is not None:
        voltage -= (
            Fraction(str(pullup.maximum_ohms))
            * Fraction(str(pullup.high_leakage.maximum_sink_ua))
            / 1_000_000
        )
    return voltage
