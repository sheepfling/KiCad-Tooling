"""Evaluate positive RC voltage-ratio logarithms without float underflow."""

from decimal import Decimal, localcontext
from fractions import Fraction

from .decimal_calculation import calculation_context


def rc_ratio_logarithm(ratio: Fraction, scale: Fraction) -> Decimal:
    """Return scale × ln(ratio) with precision for ratios close to one."""
    if ratio <= 1 or scale < 0:
        raise ValueError("RC ratio must exceed one and scale must be nonnegative")
    difference = ratio - 1
    # Decimal.adjusted avoids converting arbitrarily large integer strings.
    numerator = Decimal(difference.numerator)
    denominator = Decimal(difference.denominator)
    precision = 60 + max(0, denominator.adjusted() - numerator.adjusted())
    with localcontext(calculation_context(precision)):
        argument = Decimal(ratio.numerator) / Decimal(ratio.denominator)
        multiplier = Decimal(scale.numerator) / Decimal(scale.denominator)
        return multiplier * argument.ln()
