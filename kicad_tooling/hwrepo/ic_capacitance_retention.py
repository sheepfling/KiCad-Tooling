"""Resolve reviewed capacitor retention factors for decoupling comparisons."""

from decimal import Decimal, localcontext

from .decimal_calculation import calculation_context
from .ic_decoupling_models import IcDecouplingCapacitorRequirement


def capacitor_retention(capacitor: IcDecouplingCapacitorRequirement) -> Decimal:
    """Combine explicitly authored lower bounds for the operating envelope."""
    bounds = capacitor.capacitance_bounds
    if bounds is None:
        if capacitor.retained_capacitance_fraction == 1:
            return Decimal(1)
        return Decimal(str(capacitor.retained_capacitance_fraction))
    with localcontext(calculation_context(80)):
        return (
            Decimal(str(bounds.tolerance_fraction))
            * Decimal(str(bounds.bias_fraction))
            * Decimal(str(bounds.temperature_fraction))
        )
