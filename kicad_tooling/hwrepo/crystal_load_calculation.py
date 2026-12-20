"""Exact arithmetic for reviewed Pierce load-capacitance bounds."""

from fractions import Fraction


def crystal_load_bounds(
    values: tuple[Fraction, Fraction],
    tolerances_percent: tuple[float | None, float | None],
    stray_pf: tuple[float, float],
) -> tuple[Fraction, Fraction]:
    """Calculate the extrema of two positive series capacitors and stray capacitance."""
    tolerances = tuple(Fraction(str(value or 0)) / 100 for value in tolerances_percent)
    bounds: list[Fraction] = []
    for sign, stray in zip((-1, 1), stray_pf, strict=True):
        first, second = (
            value * (1 + sign * tolerance)
            for value, tolerance in zip(values, tolerances, strict=True)
        )
        bounds.append(first * second / (first + second) + Fraction(str(stray)))
    return bounds[0], bounds[1]
