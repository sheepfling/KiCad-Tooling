"""Bound current supplied by an ideal negative input clamp."""

from decimal import Decimal
from fractions import Fraction
from itertools import product

from .model_primitives import ElectricalPositive, NonEmptyText, StrictModel


class SignalDividerLowerClamp(StrictModel):
    """Reviewed magnitude of negative clamp voltage and allowable current."""

    clamp_below_reference_v: ElectricalPositive
    maximum_injection_a: ElectricalPositive
    basis: NonEmptyText


def divider_lower_clamp_current(
    source_minimum_v: float,
    top: float | Decimal,
    bottom: float | Decimal,
    top_tolerance: float,
    bottom_tolerance: float,
    source_minimum_ohms: float,
    source_maximum_ohms: float,
    receiver_maximum_a: float,
    clamp_magnitude_v: float,
) -> Fraction:
    """Maximize current from a negative clamp over independent DC bounds."""
    v, rt, rb, tt, bt, rslo, rshi, current, clamp = (
        Fraction(str(value))
        for value in (
            source_minimum_v,
            top,
            bottom,
            top_tolerance,
            bottom_tolerance,
            source_minimum_ohms,
            source_maximum_ohms,
            receiver_maximum_a,
            clamp_magnitude_v,
        )
    )
    if not (
        v >= 0
        and rt > 0
        and rb > 0
        and 0 <= tt < 100
        and 0 <= bt < 100
        and 0 <= rslo <= rshi
        and clamp > 0
    ):
        raise ValueError("Invalid lower clamp bounds")
    return max(
        Fraction(0),
        *(
            current - clamp / lower - (v + clamp) / (rs + upper)
            for rs, upper, lower in product(
                (rslo, rshi),
                (rt * (1 - tt / 100), rt * (1 + tt / 100)),
                (rb * (1 - bt / 100), rb * (1 + bt / 100)),
            )
        ),
    )
