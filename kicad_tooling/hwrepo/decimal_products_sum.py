"""Exact sums of products for finite decimal engineering measurements."""

from decimal import Decimal, localcontext

from .decimal_calculation import calculation_context


def decimal_products_sum(pairs: tuple[tuple[Decimal, Decimal], ...]) -> Decimal:
    """Sum finite decimal products without rounding at a fixed precision."""
    if not pairs:
        return Decimal(0)
    if any(not value.is_finite() for pair in pairs for value in pair):
        raise ValueError("Decimal products require finite measurements")
    # Each product has at most the sum of its operands' digit counts.
    # Align to the smallest exponent and reserve carry digits for the sum.
    exponents = [
        int(left.as_tuple().exponent) + int(right.as_tuple().exponent) for left, right in pairs
    ]
    lowest = min(exponents)
    highest = max(
        exponent + len(left.as_tuple().digits) + len(right.as_tuple().digits)
        for (left, right), exponent in zip(pairs, exponents, strict=True)
    )
    with localcontext(calculation_context(max(1, highest - lowest + len(str(len(pairs)))))):
        return sum((left * right for left, right in pairs), Decimal(0))
