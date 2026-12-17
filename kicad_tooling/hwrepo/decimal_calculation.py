"""Explicit decimal contexts for reproducible engineering calculations."""

from decimal import ROUND_HALF_EVEN, Context


def calculation_context(precision: int) -> Context:
    """Create a context independent of the calling thread's decimal settings."""
    return Context(
        prec=precision,
        rounding=ROUND_HALF_EVEN,
        Emin=-999999,
        Emax=999999,
        clamp=0,
        traps=[],
    )
