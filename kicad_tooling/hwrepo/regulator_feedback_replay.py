"""Replay conventional regulator calculations from retained exact evidence."""

import math
from decimal import Decimal, DecimalException
from fractions import Fraction
from typing import TYPE_CHECKING

from .regulator_divider_current import feedback_branch_current_ranges
from .regulator_divider_power import feedback_resistor_power_maxima
from .regulator_divider_voltage import feedback_resistor_voltage_maxima
from .regulator_feedback_topology import retained_regulator_topology_matches
from .regulator_headroom import regulator_headroom_margin, regulator_input_limit_exceeded
from .regulator_minimum_load import (
    maximum_load_is_exceeded,
    minimum_load_is_insufficient,
    regulator_output_load_bounds,
)
from .regulator_reverse_bias import regulator_reverse_limit_exceeded, regulator_reverse_voltage
from .regulator_thermal import regulator_thermal_bounds, thermal_load_covers_output
from .voltage_divider_math import feedback_exact_voltage_range

if TYPE_CHECKING:
    from .regulator_feedback_models import RegulatorFeedbackCoverageEntry


def retained_regulator_matches(entry: "RegulatorFeedbackCoverageEntry") -> bool:
    """Verify voltage and optional power results against their authored bounds."""
    order = entry.resistor_order
    nominal = entry.nominal_resistance_ohms
    exact = entry.nominal_resistance_decimal_ohms
    tolerances = entry.resistor_tolerance_percent
    if (
        order is None
        or len(set(order)) != 2
        or set(order) != set(nominal)
        or set(order) != set(exact)
        or (tolerances and set(tolerances) != set(order))
        or set(tolerances) != set(entry.resistor_tolerance_basis)
        or any(not 0 < value < 100 for value in tolerances.values())
    ):
        return False
    if entry.mapped_pins is None or not retained_regulator_topology_matches(
        entry.mapped_pins,
        dict(entry.pin_nets),
        entry.regulator_reference,
        order,
        entry.output_net,
        entry.reference_net,
        entry.feedback_net,
    ):
        return False
    current = entry.feedback_input_current
    if entry.formula != (
        "Vref*(1+Rupper/Rlower)+I_FB*Rupper" if current else "Vref*(1+Rupper/Rlower)"
    ):
        return False
    try:
        upper, lower = (Decimal(exact[key]) for key in order)
        if any(
            not value.is_finite() or value <= 0 or float(value) != nominal[key]
            for key, value in zip(order, (upper, lower), strict=True)
        ):
            return False
        ut, lt = (tolerances.get(key, 0) for key in order)
        ilo, ihi = (0, 0) if current is None else (current.minimum_a, current.maximum_a)
        low, high = feedback_exact_voltage_range(
            entry.feedback_reference_minimum_v,
            entry.feedback_reference_maximum_v,
            upper,
            lower,
            ut,
            lt,
            ilo,
            ihi,
        )
        if not all(math.isfinite(float(value)) and value > 0 for value in (low, high)):
            return False
        if (entry.calculated_output_minimum_v, entry.calculated_output_maximum_v) != (
            float(low),
            float(high),
        ):
            return False
        if entry.status == "COMPLETE" and (
            low < Fraction(str(entry.target_output_minimum_v))
            or high > Fraction(str(entry.target_output_maximum_v))
        ):
            return False
        if entry.reverse_bias is not None:
            if entry.headroom is None:
                return False
            reverse = regulator_reverse_voltage(entry.reverse_bias)
            if not math.isfinite(float(reverse)) or entry.calculated_reverse_voltage_v != float(
                reverse
            ):
                return False
            if entry.status == "COMPLETE" and regulator_reverse_limit_exceeded(entry.reverse_bias):
                return False
        elif entry.calculated_reverse_voltage_v is not None:
            return False
        if entry.headroom is not None:
            input_assignments = [
                nets
                for pin, nets in entry.pin_nets.items()
                if pin.casefold() == entry.headroom.input_pin.casefold()
            ]
            if input_assignments != [(entry.headroom.input_net,)]:
                return False
            if not entry.headroom.input_pin.casefold().startswith(
                f"{entry.regulator_reference}.".casefold()
            ):
                return False
            margin = regulator_headroom_margin(entry.headroom, high)
            if not math.isfinite(float(margin)) or entry.calculated_headroom_margin_v != float(
                margin
            ):
                return False
            if entry.status == "COMPLETE" and (
                margin < Fraction(str(entry.headroom.required_margin_v))
                or regulator_input_limit_exceeded(entry.headroom)
            ):
                return False
        elif entry.calculated_headroom_margin_v is not None:
            return False
        load: tuple[Fraction, Fraction] | None = None
        if entry.minimum_load is not None:
            if not tolerances:
                return False
            load = regulator_output_load_bounds(
                entry.minimum_load,
                entry.feedback_reference_minimum_v,
                entry.feedback_reference_maximum_v,
                upper,
                lower,
                ut,
                lt,
                ilo,
                ihi,
            )
            if not all(math.isfinite(float(value)) for value in load):
                return False
            if entry.calculated_output_load_a != tuple(float(value) for value in load):
                return False
            if entry.status == "COMPLETE" and (
                minimum_load_is_insufficient(entry.minimum_load, load)
                or maximum_load_is_exceeded(entry.minimum_load, load)
            ):
                return False
        elif entry.calculated_output_load_a is not None:
            return False
        if entry.thermal is not None:
            if entry.headroom is None:
                return False
            if load is not None and not thermal_load_covers_output(entry.thermal, load[1]):
                return False
            thermal = regulator_thermal_bounds(entry.thermal, entry.headroom, low)
            if not all(math.isfinite(float(value)) for value in thermal):
                return False
            if entry.calculated_thermal_bounds != tuple(float(value) for value in thermal):
                return False
            if entry.status == "COMPLETE" and thermal[1] > Fraction(
                str(entry.thermal.maximum_junction_c)
            ):
                return False
        elif entry.calculated_thermal_bounds is not None:
            return False
        current_limits = entry.current_limits
        if current_limits is not None:
            if not tolerances:
                return False
            currents = feedback_branch_current_ranges(
                entry.feedback_reference_minimum_v,
                entry.feedback_reference_maximum_v,
                upper,
                lower,
                ut,
                lt,
                ilo,
                ihi,
            )
            if not all(math.isfinite(float(value)) for value in currents):
                return False
            if entry.calculated_branch_current_a != tuple(float(value) for value in currents):
                return False
            if entry.status == "COMPLETE" and (
                currents[0] < Fraction(str(current_limits.upper_minimum_a))
                or currents[1] > Fraction(str(current_limits.upper_maximum_a))
                or currents[2] < Fraction(str(current_limits.lower_minimum_a))
                or currents[3] > Fraction(str(current_limits.lower_maximum_a))
            ):
                return False
        elif entry.calculated_branch_current_a is not None:
            return False
        voltage_limits = entry.voltage_limits
        if voltage_limits is not None:
            if not tolerances:
                return False
            uv, lv = feedback_resistor_voltage_maxima(
                entry.feedback_reference_minimum_v,
                entry.feedback_reference_maximum_v,
                upper,
                lower,
                ut,
                lt,
                ilo,
                ihi,
            )
            if not all(math.isfinite(float(value)) and value >= 0 for value in (uv, lv)):
                return False
            if (
                entry.calculated_upper_voltage_maximum_v,
                entry.calculated_lower_voltage_maximum_v,
            ) != (float(uv), float(lv)):
                return False
            if entry.status == "COMPLETE" and any(
                value
                > Fraction(str(allowance))
                * Fraction(str(voltage_limits.maximum_utilization_fraction))
                for value, allowance in (
                    (uv, voltage_limits.upper_allowable_v),
                    (lv, voltage_limits.lower_allowable_v),
                )
            ):
                return False
        elif entry.calculated_upper_voltage_maximum_v is not None:
            return False
        limits = entry.power_limits
        if limits is None:
            return entry.calculated_upper_power_maximum_w is None
        if not tolerances:
            return False
        up, down = feedback_resistor_power_maxima(
            entry.feedback_reference_minimum_v,
            entry.feedback_reference_maximum_v,
            upper,
            lower,
            ut,
            lt,
            ilo,
            ihi,
        )
        if not all(math.isfinite(float(value)) and value > 0 for value in (up, down)):
            return False
        if (entry.calculated_upper_power_maximum_w, entry.calculated_lower_power_maximum_w) != (
            float(up),
            float(down),
        ):
            return False
        return entry.status != "COMPLETE" or all(
            value <= Fraction(str(allowance)) * Fraction(str(limits.maximum_utilization_fraction))
            for value, allowance in (
                (up, limits.upper_allowable_w),
                (down, limits.lower_allowable_w),
            )
        )
    except (DecimalException, OverflowError, ValueError, ZeroDivisionError):
        return False
