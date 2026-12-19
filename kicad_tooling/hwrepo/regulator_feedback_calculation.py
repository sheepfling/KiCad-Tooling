"""Calculate reviewed regulator setpoint and optional operating limits."""

import math
from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction

from .regulator_divider_stress import evaluate_regulator_stress
from .regulator_feedback_models import RegulatorFeedbackRequirement
from .regulator_headroom import regulator_headroom_margin, regulator_input_limit_exceeded
from .regulator_minimum_load import (
    maximum_load_is_exceeded,
    minimum_load_is_insufficient,
    regulator_output_load_bounds,
)
from .regulator_reverse_bias import regulator_reverse_limit_exceeded, regulator_reverse_voltage
from .regulator_thermal import (
    regulator_thermal_bounds,
    regulator_thermal_exceeds,
    thermal_load_covers_output,
)
from .voltage_divider_math import feedback_exact_voltage_range


@dataclass(frozen=True, slots=True)
class RegulatorCalculation:
    minimum: float | None = None
    maximum: float | None = None
    reverse_voltage: float | None = None
    headroom: float | None = None
    thermal: tuple[float, float] | None = None
    load: tuple[float, float] | None = None
    current: tuple[float, float, float, float] | None = None
    voltage: tuple[float, float] | None = None
    power: tuple[float, float] | None = None
    valid: bool = True
    out_of_range: bool = False
    issues: tuple[str, ...] = ()


def calculate_regulator(
    requirement: RegulatorFeedbackRequirement, exact_values: Mapping[str, Decimal]
) -> RegulatorCalculation:
    """Calculate only after the caller has verified native topology and identity."""
    if set(exact_values) != {
        requirement.upper_resistor.reference,
        requirement.lower_resistor.reference,
    }:
        return RegulatorCalculation(
            valid=False, issues=("Regulator resistance evidence is incomplete",)
        )
    issues: list[str] = []
    calculated_minimum: float | None = None
    calculated_maximum: float | None = None
    calculation_valid = True
    out_of_range = False
    upper = lower = None
    upper_power = lower_power = None
    upper_voltage = lower_voltage = None
    branch_current = None
    headroom_margin = None
    reverse_voltage = None
    thermal_bounds = None
    output_load = None
    load_bounds: tuple[Fraction, Fraction] | None = None
    current = requirement.feedback_input_current
    if len(exact_values) == 2:
        try:
            upper = exact_values[requirement.upper_resistor.reference]
            lower = exact_values[requirement.lower_resistor.reference]
            upper_tolerance = requirement.upper_resistor.tolerance_percent
            lower_tolerance = requirement.lower_resistor.tolerance_percent
            exact_minimum, exact_maximum = feedback_exact_voltage_range(
                requirement.minimum_feedback_reference_voltage_v,
                requirement.maximum_feedback_reference_voltage_v,
                upper,
                lower,
                upper_tolerance or 0,
                lower_tolerance or 0,
                current.minimum_a if current else 0,
                current.maximum_a if current else 0,
            )
            minimum, maximum = float(exact_minimum), float(exact_maximum)
        except (OverflowError, ValueError):
            calculation_valid = False
        else:
            if (
                not math.isfinite(minimum)
                or not math.isfinite(maximum)
                or minimum <= 0
                or maximum <= 0
            ):
                calculation_valid = False
            else:
                calculated_minimum = minimum
                calculated_maximum = maximum
                if requirement.reverse_bias is not None:
                    try:
                        reverse_voltage = float(regulator_reverse_voltage(requirement.reverse_bias))
                        if not math.isfinite(reverse_voltage):
                            raise ValueError("Unsupported reverse voltage")
                    except (OverflowError, ValueError):
                        calculation_valid = False
                        reverse_voltage = None
                        issues.append(
                            "Regulator reverse-voltage calculation exceeds supported range"
                        )
                    else:
                        if regulator_reverse_limit_exceeded(requirement.reverse_bias):
                            out_of_range = True
                            issues.append(
                                f"Regulator off-state reverse voltage {reverse_voltage:g} V exceeds "
                                f"authored limit {requirement.reverse_bias.maximum_reverse_voltage_v:g} V"
                            )
                if requirement.headroom is not None:
                    exact_margin = regulator_headroom_margin(requirement.headroom, exact_maximum)
                    try:
                        headroom_margin = float(exact_margin)
                    except OverflowError:
                        headroom_margin = None
                    if headroom_margin is None or not math.isfinite(headroom_margin):
                        calculation_valid = False
                        calculated_minimum = calculated_maximum = headroom_margin = None
                    if regulator_input_limit_exceeded(requirement.headroom):
                        out_of_range = True
                        issues.append(
                            "Regulator input voltage exceeds authored target "
                            f"{requirement.headroom.maximum_operating_input_v:g} V"
                        )
                    if headroom_margin is not None and exact_margin < Fraction(
                        str(requirement.headroom.required_margin_v)
                    ):
                        out_of_range = True
                        issues.append(
                            f"Regulator input headroom {headroom_margin:g} V is below authored target "
                            f"{requirement.headroom.required_margin_v:g} V"
                        )
                if requirement.minimum_load is not None:
                    try:
                        load_bounds = regulator_output_load_bounds(
                            requirement.minimum_load,
                            requirement.minimum_feedback_reference_voltage_v,
                            requirement.maximum_feedback_reference_voltage_v,
                            upper,
                            lower,
                            upper_tolerance or 0,
                            lower_tolerance or 0,
                            current.minimum_a if current else 0,
                            current.maximum_a if current else 0,
                        )
                        output_load = (float(load_bounds[0]), float(load_bounds[1]))
                        if not all(math.isfinite(value) for value in output_load):
                            raise ValueError("Unsupported regulator output load")
                    except (OverflowError, ValueError, ZeroDivisionError):
                        calculation_valid = False
                        calculated_minimum = calculated_maximum = headroom_margin = output_load = (
                            None
                        )
                        issues.append(
                            "Regulator output-load calculation exceeds the supported range"
                        )
                    else:
                        if minimum_load_is_insufficient(requirement.minimum_load, load_bounds):
                            out_of_range = True
                            issues.append(
                                f"Regulator minimum output load {output_load[0]:g} A is below "
                                f"authored target {requirement.minimum_load.required_minimum_output_load_a:g} A"
                            )
                        if maximum_load_is_exceeded(requirement.minimum_load, load_bounds):
                            out_of_range = True
                            issues.append(
                                f"Regulator maximum output load {output_load[1]:g} A exceeds "
                                f"authored target {requirement.minimum_load.maximum_allowed_output_load_a:g} A"
                            )
                if (
                    calculation_valid
                    and requirement.thermal is not None
                    and requirement.headroom is not None
                ):
                    if load_bounds is not None and not thermal_load_covers_output(
                        requirement.thermal, load_bounds[1]
                    ):
                        calculation_valid = False
                        issues.append(
                            "Regulator thermal load bound does not cover the reviewed output load"
                        )
                    try:
                        power, junction = regulator_thermal_bounds(
                            requirement.thermal, requirement.headroom, exact_minimum
                        )
                        thermal_bounds = (float(power), float(junction))
                    except (OverflowError, ValueError):
                        thermal_bounds = None
                    if thermal_bounds is None or not all(math.isfinite(v) for v in thermal_bounds):
                        calculation_valid = False
                        calculated_minimum = calculated_maximum = headroom_margin = (
                            thermal_bounds
                        ) = None
                        issues.append(
                            "Regulator thermal calculation exceeds the supported numeric range"
                        )
                    elif regulator_thermal_exceeds(
                        requirement.thermal, requirement.headroom, exact_minimum
                    ):
                        out_of_range = True
                        issues.append(
                            f"Regulator junction temperature {thermal_bounds[1]:g} °C exceeds "
                            f"authored target {requirement.thermal.maximum_junction_c:g} °C"
                        )
                if calculated_minimum is not None and (
                    exact_minimum < Fraction(str(requirement.minimum_target_output_voltage_v))
                    or exact_maximum > Fraction(str(requirement.maximum_target_output_voltage_v))
                ):
                    out_of_range = True
                    issues.append(
                        f"Calculated output range {calculated_minimum:g}–"
                        f"{calculated_maximum:g} V is outside authored target "
                        f"{requirement.minimum_target_output_voltage_v:g}–"
                        f"{requirement.maximum_target_output_voltage_v:g} V"
                    )
        if calculation_valid and upper is not None and lower is not None:
            try:
                stress = evaluate_regulator_stress(requirement, upper, lower)
            except (OverflowError, ValueError, ZeroDivisionError):
                calculation_valid = False
                calculated_minimum = calculated_maximum = headroom_margin = thermal_bounds = (
                    output_load
                ) = None
                issues.append("Regulator stress calculation exceeds the supported numeric range")
            else:
                if stress.power is not None:
                    upper_power, lower_power = stress.power
                if stress.voltage is not None:
                    upper_voltage, lower_voltage = stress.voltage
                branch_current = stress.current
                out_of_range = out_of_range or bool(stress.issues)
                issues.extend(stress.issues)
        if not calculation_valid:
            calculated_minimum = calculated_maximum = headroom_margin = None
            thermal_bounds = output_load = branch_current = reverse_voltage = None
            upper_power = lower_power = upper_voltage = lower_voltage = None
            issues.append(
                "Calculated output range is nonpositive or exceeds the supported finite numeric range"
            )

    return RegulatorCalculation(
        reverse_voltage=reverse_voltage,
        minimum=calculated_minimum,
        maximum=calculated_maximum,
        headroom=headroom_margin,
        thermal=thermal_bounds,
        load=output_load,
        current=branch_current,
        voltage=None
        if upper_voltage is None or lower_voltage is None
        else (upper_voltage, lower_voltage),
        power=None if upper_power is None or lower_power is None else (upper_power, lower_power),
        valid=calculation_valid,
        out_of_range=out_of_range,
        issues=tuple(issues),
    )
