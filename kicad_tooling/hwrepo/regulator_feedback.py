"""Deterministic checks for explicitly mapped regulator feedback dividers."""

from __future__ import annotations

from collections.abc import Mapping
from collections.abc import Set as AbstractSet
from decimal import Decimal

from .casefold_mapping_lookup import lookup_unique_casefold as _lookup
from .component_source_identity import component_identity_issues
from .native_exact_pin_evidence import exact_pin_assignments, exact_pin_metadata
from .native_pin_identity import is_native_pin_reference, native_pin_key
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import (
    native_open_pins,
    netlist_pin_inventory_contains,
)
from .regulator_feedback_calculation import RegulatorCalculation, calculate_regulator
from .regulator_feedback_models import (
    RegulatorFeedbackCoverageEntry,
    RegulatorFeedbackCoverageReport,
    RegulatorFeedbackMap,
    RegulatorFeedbackRequirement,
)
from .regulator_feedback_topology import RegulatorFeedbackPins
from .resistor_inventory import unparsed_resistors_on_net
from .resistor_paths import (
    direct_resistors,
    resistance_decimal_ohms,
)


def _entry(
    requirement: RegulatorFeedbackRequirement,
    observed: NetlistContract,
    exact_assignments: Mapping[tuple[str, str], str],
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
        if not is_native_pin_reference(pin) or native_pin_key(pin) not in exact_assignments:
            issues.append(f"{pin} has no unique exact native connected assignment")
            pins_valid = False
        if pin.casefold() not in pin_evidence:
            issues.append(f"{pin} has no native pin evidence")
            pins_valid = False
        exact_net = (
            exact_assignments.get(native_pin_key(pin)) if is_native_pin_reference(pin) else None
        )
        observed_pin_nets[pin] = (exact_net,) if exact_net is not None else ()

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
        observed_function = exact_pin_metadata(observed.pin_functions, pin)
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
    value_out_of_range = False
    for resistor in (requirement.upper_resistor, requirement.lower_resistor):
        component = _lookup(observed.components, resistor.reference)
        parsed = None if component is None else resistance_decimal_ohms(component.value)
        if parsed is None or not parsed.is_finite() or parsed <= 0:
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
            value_out_of_range = True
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

    calculation = (
        calculate_regulator(requirement, exact_values)
        if identity_valid
        and pins_valid
        and nets_valid
        and values_valid
        and len(nominal_values) == 2
        else RegulatorCalculation(valid=False)
    )
    issues.extend(calculation.issues)
    current = requirement.feedback_input_current
    calculated_minimum, calculated_maximum = calculation.minimum, calculation.maximum
    headroom_margin, thermal_bounds, output_load = (
        calculation.headroom,
        calculation.thermal,
        calculation.load,
    )
    branch_current = calculation.current
    upper_voltage, lower_voltage = calculation.voltage or (None, None)
    upper_power, lower_power = calculation.power or (None, None)
    calculation_valid = calculation.valid

    if (
        not identity_valid
        or not pins_valid
        or not nets_valid
        or not values_valid
        or not calculation_valid
    ):
        status = "INCOMPLETE"
    elif value_out_of_range or calculation.out_of_range:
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
        reverse_bias=requirement.reverse_bias,
        calculated_reverse_voltage_v=calculation.reverse_voltage,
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
        mapped_pins=RegulatorFeedbackPins(
            output=requirement.output_pin,
            feedback=requirement.feedback_pin,
            upper_rail=requirement.upper_resistor.rail_pin,
            upper_feedback=requirement.upper_resistor.feedback_pin,
            lower_feedback=requirement.lower_resistor.feedback_pin,
            lower_reference=requirement.lower_resistor.rail_pin,
        ),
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
    exact_assignments = exact_pin_assignments(observed)
    dnp_references = {reference.casefold() for reference in observed.dnp_components}
    entries = tuple(
        _entry(requirement, observed, exact_assignments, dnp_references)
        for requirement in specification.regulators
    )
    status = "INCOMPLETE" if any(entry.status == "INCOMPLETE" for entry in entries) else "COMPLETE"
    return RegulatorFeedbackCoverageReport(
        status=status,
        netlist_sha256=netlist_sha256,
        entries=entries,
    )
