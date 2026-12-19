"""Deterministic checks for explicitly mapped regulator feedback dividers."""

from __future__ import annotations

import math
from collections.abc import Mapping
from collections.abc import Set as AbstractSet
from decimal import Decimal
from fractions import Fraction

from .casefold_mapping_lookup import lookup_unique_casefold as _lookup
from .component_source_identity import component_identity_issues
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import (
    native_open_pins,
    netlist_pin_inventory_contains,
    netlist_pin_net_index,
)
from .regulator_divider_current import feedback_branch_current_ranges
from .regulator_divider_power import feedback_resistor_power_maxima
from .regulator_divider_voltage import feedback_resistor_voltage_maxima
from .regulator_feedback_models import (
    RegulatorFeedbackCoverageEntry,
    RegulatorFeedbackCoverageReport,
    RegulatorFeedbackMap,
    RegulatorFeedbackRequirement,
)
from .resistor_inventory import unparsed_resistors_on_net
from .resistor_paths import (
    direct_resistors,
    resistance_decimal_ohms,
)
from .voltage_divider_math import feedback_exact_voltage_range


def _entry(
    requirement: RegulatorFeedbackRequirement,
    observed: NetlistContract,
    pins_by_net: Mapping[str, AbstractSet[str]],
    dnp_references: AbstractSet[str],
) -> RegulatorFeedbackCoverageEntry:
    issues: list[str] = []
    identity_issues = component_identity_issues(
        observed,
        requirement.regulator_reference,
        requirement.expected_regulator_value,
        requirement.expected_regulator_symbol,
        requirement.expected_regulator_footprint,
    )
    issues.extend(identity_issues)
    identity_valid = not identity_issues
    for resistor in (requirement.upper_resistor, requirement.lower_resistor):
        identity_issues = component_identity_issues(
            observed,
            resistor.reference,
            None,
            resistor.expected_symbol,
            resistor.expected_footprint,
        )
        issues.extend(identity_issues)
        identity_valid = not identity_issues and identity_valid

    mapped_references = (
        requirement.regulator_reference,
        requirement.upper_resistor.reference,
        requirement.lower_resistor.reference,
    )
    dnp = tuple(
        reference for reference in mapped_references if reference.casefold() in dnp_references
    )
    if dnp:
        issues.append(
            f"Mapped regulator-divider components are marked not fitted: {', '.join(dnp)}"
        )
        identity_valid = False

    all_pins = (
        requirement.output_pin,
        requirement.feedback_pin,
        requirement.upper_resistor.rail_pin,
        requirement.upper_resistor.feedback_pin,
        requirement.lower_resistor.feedback_pin,
        requirement.lower_resistor.rail_pin,
    )
    observed_pin_nets: dict[str, tuple[str, ...]] = {}
    pin_evidence = {
        pin.casefold()
        for pin in (
            *observed.pin_functions,
            *observed.pin_electrical_types,
            *(item for net_pins in observed.nets.values() for item in net_pins),
        )
    }
    pins_valid = True
    open_pins = native_open_pins(observed)
    for pin in all_pins:
        if pin.casefold() in open_pins:
            issues.append(f"{pin} is explicitly unconnected in native evidence")
            pins_valid = False
        inventory = netlist_pin_inventory_contains(observed, pin)
        if inventory is None:
            issues.append(f"{pin} has no native component-pin inventory")
            pins_valid = False
        elif not inventory:
            issues.append(f"{pin} is absent from the native component-pin inventory")
            pins_valid = False
        if pin.casefold() not in pin_evidence:
            issues.append(f"{pin} has no native pin evidence")
            pins_valid = False
        observed_pin_nets[pin] = tuple(sorted(pins_by_net.get(pin.casefold(), ())))

    for pin, expected_function in (
        (requirement.output_pin, requirement.expected_output_pin_function),
        (requirement.feedback_pin, requirement.expected_feedback_pin_function),
    ):
        observed_function = _lookup(observed.pin_functions, pin)
        if observed_function is None:
            issues.append(f"{pin} has no native symbol pin function")
            pins_valid = False
        elif observed_function.strip().casefold() != expected_function.strip().casefold():
            issues.append(f"{pin} function is {observed_function}; expected {expected_function}")
            pins_valid = False

    expected_fixed_nets = (
        (requirement.output_pin, requirement.output_net, "regulator output"),
        (requirement.upper_resistor.rail_pin, requirement.output_net, "upper-resistor output"),
        (
            requirement.lower_resistor.rail_pin,
            requirement.reference_net,
            "lower-resistor reference",
        ),
    )
    nets_valid = True
    for pin, expected_net, role in expected_fixed_nets:
        actual = observed_pin_nets[pin]
        if actual != (expected_net,):
            issues.append(
                f"{role} pin {pin} is on {', '.join(actual) or 'unconnected'}; "
                f"expected {expected_net}"
            )
            nets_valid = False

    feedback_pins = (
        requirement.feedback_pin,
        requirement.upper_resistor.feedback_pin,
        requirement.lower_resistor.feedback_pin,
    )
    feedback_assignments = [observed_pin_nets[pin] for pin in feedback_pins]
    feedback_net: str | None = None
    if (
        all(len(nets) == 1 for nets in feedback_assignments)
        and len({nets[0] for nets in feedback_assignments}) == 1
    ):
        feedback_net = feedback_assignments[0][0]
        if feedback_net.casefold() in {
            requirement.output_net.casefold(),
            requirement.reference_net.casefold(),
        }:
            issues.append("Regulator feedback node is shorted to the output or reference net")
            nets_valid = False
            feedback_net = None
    else:
        issues.append(
            "Regulator FB pin and both divider feedback pins must share one uniquely assigned net; "
            f"observed {feedback_assignments}"
        )
        nets_valid = False

    nominal_values: dict[str, float] = {}
    exact_values: dict[str, Decimal] = {}
    values_valid = True
    for resistor in (requirement.upper_resistor, requirement.lower_resistor):
        component = _lookup(observed.components, resistor.reference)
        parsed = None if component is None else resistance_decimal_ohms(component.value)
        if parsed is None or not math.isfinite(parsed) or parsed <= 0:
            issues.append(
                f"{resistor.reference} value {getattr(component, 'value', '<missing>')} "
                "is not a supported positive nominal resistance"
            )
            values_valid = False
            continue
        nominal_values[resistor.reference] = float(parsed)
        exact_values[resistor.reference] = parsed
        if not (
            Decimal(str(resistor.minimum_nominal_resistance_ohms))
            <= parsed
            <= Decimal(str(resistor.maximum_nominal_resistance_ohms))
        ):
            issues.append(
                f"{resistor.reference} is {parsed} Ω; authored nominal range is "
                f"{resistor.minimum_nominal_resistance_ohms:g}–"
                f"{resistor.maximum_nominal_resistance_ohms:g} Ω"
            )

    mapped_resistors = {
        requirement.upper_resistor.reference.casefold(),
        requirement.lower_resistor.reference.casefold(),
    }
    extra_feedback_resistors = tuple(
        resistor.reference
        for resistor in direct_resistors(
            observed, include_zero_ohm=True, include_device_r_symbol=True
        )
        if resistor.reference.casefold() not in mapped_resistors
        and feedback_net is not None
        and feedback_net in (resistor.first_net, resistor.second_net)
    )
    if extra_feedback_resistors:
        issues.append(
            "Unmapped fitted resistors touch the feedback node and may change its DC setpoint: "
            + ", ".join(extra_feedback_resistors)
        )
        nets_valid = False
    unknown_feedback_resistors = (
        ()
        if feedback_net is None
        else tuple(
            reference
            for reference in unparsed_resistors_on_net(observed, feedback_net)
            if reference.casefold() not in mapped_resistors
        )
    )
    if unknown_feedback_resistors:
        issues.append(
            "Unmapped fitted resistors with unsupported values touch the feedback node: "
            + ", ".join(unknown_feedback_resistors)
        )
        nets_valid = False

    calculated_minimum: float | None = None
    calculated_maximum: float | None = None
    calculation_valid = True
    upper_power = lower_power = None
    upper_voltage = lower_voltage = None
    branch_current = None
    current = requirement.feedback_input_current
    if identity_valid and pins_valid and nets_valid and values_valid and len(nominal_values) == 2:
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
                if exact_minimum < Fraction(
                    str(requirement.minimum_target_output_voltage_v)
                ) or exact_maximum > Fraction(str(requirement.maximum_target_output_voltage_v)):
                    issues.append(
                        f"Calculated output range {calculated_minimum:g}–"
                        f"{calculated_maximum:g} V is outside authored target "
                        f"{requirement.minimum_target_output_voltage_v:g}–"
                        f"{requirement.maximum_target_output_voltage_v:g} V"
                    )
        if calculation_valid and requirement.power_limits is not None:
            limits = requirement.power_limits
            try:
                upper_exact, lower_exact = feedback_resistor_power_maxima(
                    requirement.minimum_feedback_reference_voltage_v,
                    requirement.maximum_feedback_reference_voltage_v,
                    exact_values[requirement.upper_resistor.reference],
                    exact_values[requirement.lower_resistor.reference],
                    requirement.upper_resistor.tolerance_percent or 0,
                    requirement.lower_resistor.tolerance_percent or 0,
                    current.minimum_a if current else 0,
                    current.maximum_a if current else 0,
                )
                upper_power, lower_power = float(upper_exact), float(lower_exact)
                if not all(
                    math.isfinite(value) and value > 0 for value in (upper_power, lower_power)
                ):
                    raise ValueError("Unsupported feedback power")
            except (OverflowError, ValueError, ZeroDivisionError):
                upper_power = lower_power = None
                calculation_valid = False
            else:
                for reference, power, allowance in (
                    (requirement.upper_resistor.reference, upper_exact, limits.upper_allowable_w),
                    (requirement.lower_resistor.reference, lower_exact, limits.lower_allowable_w),
                ):
                    if power > Fraction(str(allowance)) * Fraction(
                        str(limits.maximum_utilization_fraction)
                    ):
                        issues.append(
                            f"{reference} dissipation exceeds authored target {allowance:g} W × "
                            f"{limits.maximum_utilization_fraction:g}"
                        )
        if calculation_valid and requirement.voltage_limits is not None:
            voltage_limits = requirement.voltage_limits
            try:
                upper_exact_v, lower_exact_v = feedback_resistor_voltage_maxima(
                    requirement.minimum_feedback_reference_voltage_v,
                    requirement.maximum_feedback_reference_voltage_v,
                    exact_values[requirement.upper_resistor.reference],
                    exact_values[requirement.lower_resistor.reference],
                    requirement.upper_resistor.tolerance_percent or 0,
                    requirement.lower_resistor.tolerance_percent or 0,
                    current.minimum_a if current else 0,
                    current.maximum_a if current else 0,
                )
                upper_voltage, lower_voltage = float(upper_exact_v), float(lower_exact_v)
                if not all(
                    math.isfinite(value) and value >= 0 for value in (upper_voltage, lower_voltage)
                ):
                    raise ValueError("Unsupported feedback voltage stress")
            except (OverflowError, ValueError, ZeroDivisionError):
                upper_voltage = lower_voltage = None
                calculation_valid = False
            else:
                for reference, voltage, allowance in (
                    (
                        requirement.upper_resistor.reference,
                        upper_exact_v,
                        voltage_limits.upper_allowable_v,
                    ),
                    (
                        requirement.lower_resistor.reference,
                        lower_exact_v,
                        voltage_limits.lower_allowable_v,
                    ),
                ):
                    if voltage > Fraction(str(allowance)) * Fraction(
                        str(voltage_limits.maximum_utilization_fraction)
                    ):
                        issues.append(
                            f"{reference} working voltage exceeds authored target {allowance:g} V × "
                            f"{voltage_limits.maximum_utilization_fraction:g}"
                        )
        if calculation_valid and requirement.current_limits is not None:
            limits_i = requirement.current_limits
            try:
                exact_currents = feedback_branch_current_ranges(
                    requirement.minimum_feedback_reference_voltage_v,
                    requirement.maximum_feedback_reference_voltage_v,
                    exact_values[requirement.upper_resistor.reference],
                    exact_values[requirement.lower_resistor.reference],
                    requirement.upper_resistor.tolerance_percent or 0,
                    requirement.lower_resistor.tolerance_percent or 0,
                    current.minimum_a if current else 0,
                    current.maximum_a if current else 0,
                )
                branch_current = (
                    float(exact_currents[0]),
                    float(exact_currents[1]),
                    float(exact_currents[2]),
                    float(exact_currents[3]),
                )
                if not all(math.isfinite(value) for value in branch_current):
                    raise ValueError("Unsupported feedback branch current")
            except (OverflowError, ValueError, ZeroDivisionError):
                branch_current = None
                calculation_valid = False
            else:
                for reference, low, high, minimum, maximum in (
                    (
                        requirement.upper_resistor.reference,
                        *exact_currents[:2],
                        limits_i.upper_minimum_a,
                        limits_i.upper_maximum_a,
                    ),
                    (
                        requirement.lower_resistor.reference,
                        *exact_currents[2:],
                        limits_i.lower_minimum_a,
                        limits_i.lower_maximum_a,
                    ),
                ):
                    if low < Fraction(str(minimum)) or high > Fraction(str(maximum)):
                        issues.append(
                            f"{reference} branch current exceeds authored target {minimum:g}–{maximum:g} A"
                        )
        if not calculation_valid:
            issues.append(
                "Calculated output range is nonpositive or exceeds the supported finite numeric range"
            )

    value_out_of_range = any("authored nominal range" in issue for issue in issues)
    output_out_of_range = any(
        "outside authored target" in issue
        or "dissipation exceeds authored target" in issue
        or "working voltage exceeds authored target" in issue
        or "branch current exceeds authored target" in issue
        for issue in issues
    )
    if (
        not identity_valid
        or not pins_valid
        or not nets_valid
        or not values_valid
        or not calculation_valid
    ):
        status = "INCOMPLETE"
    elif value_out_of_range or output_out_of_range:
        status = "OUT_OF_RANGE"
    else:
        status = "COMPLETE"

    return RegulatorFeedbackCoverageEntry(
        id=requirement.id,
        regulator_reference=requirement.regulator_reference,
        status=status,
        output_net=requirement.output_net,
        reference_net=requirement.reference_net,
        feedback_net=feedback_net,
        formula=("Vref*(1+Rupper/Rlower)+I_FB*Rupper" if current else "Vref*(1+Rupper/Rlower)"),
        feedback_input_current=current,
        power_limits=requirement.power_limits,
        current_limits=requirement.current_limits,
        calculated_branch_current_a=branch_current,
        voltage_limits=requirement.voltage_limits,
        calculated_upper_voltage_maximum_v=upper_voltage,
        calculated_lower_voltage_maximum_v=lower_voltage,
        calculated_upper_power_maximum_w=upper_power,
        calculated_lower_power_maximum_w=lower_power,
        feedback_reference_minimum_v=requirement.minimum_feedback_reference_voltage_v,
        feedback_reference_maximum_v=requirement.maximum_feedback_reference_voltage_v,
        target_output_minimum_v=requirement.minimum_target_output_voltage_v,
        target_output_maximum_v=requirement.maximum_target_output_voltage_v,
        nominal_resistance_ohms=nominal_values,
        nominal_resistance_decimal_ohms={key: str(value) for key, value in exact_values.items()},
        resistor_order=(requirement.upper_resistor.reference, requirement.lower_resistor.reference),
        resistor_tolerance_percent={
            item.reference: item.tolerance_percent
            for item in (requirement.upper_resistor, requirement.lower_resistor)
            if item.tolerance_percent is not None
        },
        resistor_tolerance_basis={
            item.reference: item.tolerance_basis
            for item in (requirement.upper_resistor, requirement.lower_resistor)
            if item.tolerance_basis is not None
        },
        calculated_output_minimum_v=calculated_minimum,
        calculated_output_maximum_v=calculated_maximum,
        pin_nets=observed_pin_nets,
        basis=requirement.basis,
        issues=tuple(issues),
    )


def scan_regulator_feedback_map(
    specification: RegulatorFeedbackMap,
    observed: NetlistContract,
    netlist_sha256: str,
) -> RegulatorFeedbackCoverageReport:
    """Check authored conventional feedback dividers against one native netlist export."""
    pins_by_net = netlist_pin_net_index(observed)
    dnp_references = {reference.casefold() for reference in observed.dnp_components}
    entries = tuple(
        _entry(requirement, observed, pins_by_net, dnp_references)
        for requirement in specification.regulators
    )
    status = "INCOMPLETE" if any(entry.status == "INCOMPLETE" for entry in entries) else "COMPLETE"
    return RegulatorFeedbackCoverageReport(
        status=status,
        netlist_sha256=netlist_sha256,
        entries=entries,
    )
