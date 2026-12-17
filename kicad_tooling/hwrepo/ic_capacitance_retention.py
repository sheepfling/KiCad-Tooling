"""Resolve reviewed capacitor retention factors for decoupling comparisons."""

from decimal import ROUND_HALF_EVEN, Context, Decimal, localcontext

from .ic_decoupling_models import IcDecouplingCapacitorRequirement


def capacitor_retention(capacitor: IcDecouplingCapacitorRequirement) -> Decimal:
    """Combine explicitly authored lower bounds for the operating envelope."""
    bounds = capacitor.capacitance_bounds
    if bounds is None:
        if capacitor.retained_capacitance_fraction == 1:
            return Decimal(1)
        return Decimal(str(capacitor.retained_capacitance_fraction))
    with localcontext(
        Context(prec=80, rounding=ROUND_HALF_EVEN, Emin=-999999, Emax=999999, clamp=0, traps=[])
    ):
        return (
            Decimal(str(bounds.tolerance_fraction))
            * Decimal(str(bounds.bias_fraction))
            * Decimal(str(bounds.temperature_fraction))
        )
