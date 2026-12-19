"""Single-pole acquisition bounds with an optional residual-voltage target."""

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
