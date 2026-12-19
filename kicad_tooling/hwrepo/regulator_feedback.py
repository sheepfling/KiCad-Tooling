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
from .regulator_divider_stress import evaluate_regulator_stress
from .regulator_feedback_models import (
    RegulatorFeedbackCoverageEntry,
    RegulatorFeedbackCoverageReport,
    RegulatorFeedbackMap,
    RegulatorFeedbackRequirement,
)
from .regulator_headroom import regulator_headroom_margin, regulator_input_limit_exceeded
from .regulator_minimum_load import minimum_load_is_insufficient, regulator_output_load_bounds
from .regulator_thermal import regulator_thermal_bounds, regulator_thermal_exceeds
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
    if requirement.headroom is not None:
        all_pins = (*all_pins, requirement.headroom.input_pin)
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

    function_pairs = (
        (requirement.output_pin, requirement.expected_output_pin_function),
        (requirement.feedback_pin, requirement.expected_feedback_pin_function),
    )
    if requirement.headroom is not None:
        function_pairs = (
            *function_pairs,
            (requirement.headroom.input_pin, requirement.headroom.expected_input_pin_function),
        )
    for pin, expected_function in function_pairs:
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
    if requirement.headroom is not None:
        expected_fixed_nets = (
            *expected_fixed_nets,
            (requirement.headroom.input_pin, requirement.headroom.input_net, "regulator input"),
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
    upper = lower = None
    upper_power = lower_power = None
    upper_voltage = lower_voltage = None
    branch_current = None
    headroom_margin = None
    thermal_bounds = None
    output_load = None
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
                        issues.append(
                            "Regulator input voltage exceeds authored target "
                            f"{requirement.headroom.maximum_operating_input_v:g} V"
                        )
                    if headroom_margin is not None and exact_margin < Fraction(
                        str(requirement.headroom.required_margin_v)
                    ):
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
                            issues.append(
                                f"Regulator minimum output load {output_load[0]:g} A is below "
                                f"authored target {requirement.minimum_load.required_minimum_output_load_a:g} A"
                            )
                if requirement.thermal is not None and requirement.headroom is not None:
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
                        issues.append(
                            f"Regulator junction temperature {thermal_bounds[1]:g} °C exceeds "
                            f"authored target {requirement.thermal.maximum_junction_c:g} °C"
                        )
                if calculated_minimum is not None and (
                    exact_minimum < Fraction(str(requirement.minimum_target_output_voltage_v))
                    or exact_maximum > Fraction(str(requirement.maximum_target_output_voltage_v))
                ):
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
                issues.extend(stress.issues)
        if not calculation_valid:
            calculated_minimum = calculated_maximum = headroom_margin = None
            thermal_bounds = output_load = branch_current = None
            upper_power = lower_power = upper_voltage = lower_voltage = None
            issues.append(
                "Calculated output range is nonpositive or exceeds the supported finite numeric range"
            )

    value_out_of_range = any("authored nominal range" in issue for issue in issues)
    output_out_of_range = any(
        "outside authored target" in issue
        or "dissipation exceeds authored target" in issue
        or "working voltage exceeds authored target" in issue
        or "branch current exceeds authored target" in issue
        or "headroom" in issue
        or "input voltage exceeds authored target" in issue
        or "junction temperature" in issue
        or "minimum output load" in issue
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
        minimum_load=requirement.minimum_load,
        calculated_output_load_a=output_load,
        thermal=requirement.thermal,
        calculated_thermal_bounds=thermal_bounds,
        headroom=requirement.headroom,
        calculated_headroom_margin_v=headroom_margin,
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
