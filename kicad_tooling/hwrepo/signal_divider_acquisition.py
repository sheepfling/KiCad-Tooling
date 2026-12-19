"""Single-pole acquisition bounds with an optional residual-voltage target."""

import math
from decimal import ROUND_CEILING, Decimal, localcontext
from fractions import Fraction
from typing import TYPE_CHECKING

from .voltage_divider_math import divider_acquisition_required_ns

if TYPE_CHECKING:
    from .signal_divider_models import SignalDividerAcquisitionBudget


def divider_required_acquisition_ns(
    driving_ohms: Fraction, budget: "SignalDividerAcquisitionBudget"
) -> Fraction:
    """Use the stricter of the authored time constants and residual target.

    The optional logarithm is rounded upward at 50-digit precision. The
    caller supplies a reviewed worst-case step and error.
    """
    constants = Fraction(str(budget.required_time_constants))
    if budget.maximum_input_step_v is not None and (
        budget.maximum_residual_error_v is not None or budget.adc_resolution_bits is not None
    ):
        with localcontext() as context:
            context.prec = 50
            context.rounding = ROUND_CEILING
            if budget.adc_resolution_bits is not None and budget.adc_full_scale_v is not None:
                ratio = (
                    Decimal(str(budget.maximum_input_step_v))
                    * (2 ** (budget.adc_resolution_bits + 1))
                    / Decimal(str(budget.adc_full_scale_v))
                )
            else:
                ratio = Decimal(str(budget.maximum_input_step_v)) / Decimal(
                    str(budget.maximum_residual_error_v)
                )
            if ratio > 1:
                constants = max(constants, Fraction(ratio.ln().next_plus()))
    return divider_acquisition_required_ns(
        driving_ohms,
        budget.maximum_switch_resistance_ohms,
        budget.maximum_sampling_capacitance_pf,
        constants,
    )


def bounded_divider_acquisition(
    driving_exact: Fraction, budget: "SignalDividerAcquisitionBudget"
) -> tuple[float | None, str | None, bool]:
    """Return a finite acquisition bound and any reviewed-budget violation."""
    try:
        required = divider_required_acquisition_ns(driving_exact, budget)
        displayed = float(required)
        if not math.isfinite(displayed) or displayed <= 0:
            raise ValueError("Unsupported acquisition time")
    except (OverflowError, ValueError):
        return None, None, False
    if required > Fraction(str(budget.available_acquisition_ns)):
        return (
            displayed,
            (
                f"Calculated acquisition requirement {displayed:g} ns "
                f"exceeds authored target {budget.available_acquisition_ns:g} ns"
            ),
            True,
        )
    return displayed, None, True
