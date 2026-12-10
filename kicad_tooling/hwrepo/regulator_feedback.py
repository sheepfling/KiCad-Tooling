"""Deterministic checks for explicitly mapped regulator feedback dividers."""

from __future__ import annotations

import math
from collections.abc import Set as AbstractSet

from .casefold_mapping_lookup import lookup_unique_casefold as _lookup
from .component_source_identity import component_identity_issues
from .design_lint_component_map_identity import component_map_sha256
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import (
    NetlistPinEvidenceIndex,
    netlist_pin_evidence_index,
    netlist_pin_inventory_contains,
)
from .regulator_feedback_models import (
    RegulatorFeedbackCoverageEntry,
    RegulatorFeedbackCoverageReport,
    RegulatorFeedbackMap,
    RegulatorFeedbackRequirement,
)
from .resistor_paths import (
    direct_resistors,
    resistance_ohms,
)
from .voltage_divider_math import (
    divider_feedback_output_temperature_range,
    divider_feedback_output_voltage_range,
    divider_tap_fraction,
    resistor_worst_case_range,
)


def _entry(
    requirement: RegulatorFeedbackRequirement,
    observed: NetlistContract,
    pin_evidence: NetlistPinEvidenceIndex,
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
    pins_valid = True
    for pin in all_pins:
        inventory = netlist_pin_inventory_contains(observed, pin)
        if inventory is None:
            issues.append(f"{pin} has no native component-pin inventory")
            pins_valid = False
        elif not inventory:
            issues.append(f"{pin} is absent from the native component-pin inventory")
            pins_valid = False
        if pin.casefold() not in pin_evidence.observed_pin_evidence_keys:
            issues.append(f"{pin} has no native pin evidence")
            pins_valid = False
        observed_pin_nets[pin] = tuple(sorted(pin_evidence.net_assignments.get(pin.casefold(), ())))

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
    values_valid = True
    for resistor in (requirement.upper_resistor, requirement.lower_resistor):
        component = _lookup(observed.components, resistor.reference)
        parsed = None if component is None else resistance_ohms(component.value)
        if parsed is None or not math.isfinite(parsed) or parsed <= 0:
            issues.append(
                f"{resistor.reference} value {getattr(component, 'value', '<missing>')} "
                "is not a supported positive nominal resistance"
            )
            values_valid = False
            continue
        nominal_values[resistor.reference] = parsed
        if not (
            resistor.minimum_nominal_resistance_ohms
            <= parsed
            <= resistor.maximum_nominal_resistance_ohms
        ):
            issues.append(
                f"{resistor.reference} is {parsed:g} Ω; authored nominal range is "
                f"{resistor.minimum_nominal_resistance_ohms:g}–"
                f"{resistor.maximum_nominal_resistance_ohms:g} Ω"
            )

    mapped_resistors = {
        requirement.upper_resistor.reference.casefold(),
        requirement.lower_resistor.reference.casefold(),
    }
    extra_feedback_resistors = tuple(
        resistor.reference
        for resistor in direct_resistors(observed)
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

    calculated_minimum: float | None = None
    calculated_maximum: float | None = None
    calculated_tolerance_minimum: float | None = None
    calculated_tolerance_maximum: float | None = None
    calculated_temperature_minimum: float | None = None
    calculated_temperature_maximum: float | None = None
    calculation_valid = True
    if identity_valid and pins_valid and nets_valid and values_valid and len(nominal_values) == 2:
        try:
            tap_fraction = divider_tap_fraction(
                nominal_values[requirement.upper_resistor.reference],
                nominal_values[requirement.lower_resistor.reference],
            )
            ratio = 1.0 / tap_fraction
            minimum = requirement.minimum_feedback_reference_voltage_v * ratio
            maximum = requirement.maximum_feedback_reference_voltage_v * ratio
        except (OverflowError, ValueError):
            calculation_valid = False
            issues.append(
                "Calculated nominal output range exceeds the supported finite numeric range"
            )
        else:
            if not math.isfinite(minimum) or not math.isfinite(maximum):
                calculation_valid = False
                issues.append(
                    "Calculated nominal output range exceeds the supported finite numeric range"
                )
            else:
                calculated_minimum = minimum
                calculated_maximum = maximum
                if (
                    calculated_minimum < requirement.minimum_target_output_voltage_v
                    or calculated_maximum > requirement.maximum_target_output_voltage_v
                ):
                    issues.append(
                        f"Calculated nominal output range {calculated_minimum:g}–"
                        f"{calculated_maximum:g} V is outside authored target "
                        f"{requirement.minimum_target_output_voltage_v:g}–"
                        f"{requirement.maximum_target_output_voltage_v:g} V"
                    )
            upper = requirement.upper_resistor
            lower = requirement.lower_resistor
            if calculation_valid and upper.maximum_tolerance_percent is not None:
                assert lower.maximum_tolerance_percent is not None
                try:
                    tolerance_minimum, tolerance_maximum = divider_feedback_output_voltage_range(
                        requirement.minimum_feedback_reference_voltage_v,
                        requirement.maximum_feedback_reference_voltage_v,
                        nominal_values[upper.reference],
                        nominal_values[lower.reference],
                        upper.maximum_tolerance_percent,
                        lower.maximum_tolerance_percent,
                    )
                except (OverflowError, ValueError):
                    calculation_valid = False
                    issues.append(
                        "Calculated tolerance-bounded output range exceeds the supported "
                        "finite numeric range"
                    )
                else:
                    if not math.isfinite(tolerance_minimum) or not math.isfinite(tolerance_maximum):
                        calculation_valid = False
                        issues.append(
                            "Calculated tolerance-bounded output range exceeds the supported "
                            "finite numeric range"
                        )
                    else:
                        calculated_tolerance_minimum = tolerance_minimum
                        calculated_tolerance_maximum = tolerance_maximum
                        if (
                            tolerance_minimum < requirement.minimum_target_output_voltage_v
                            or tolerance_maximum > requirement.maximum_target_output_voltage_v
                        ):
                            issues.append(
                                "Calculated tolerance-bounded output range "
                                f"{tolerance_minimum:g}–{tolerance_maximum:g} V is outside "
                                "authored target "
                                f"{requirement.minimum_target_output_voltage_v:g}–"
                                f"{requirement.maximum_target_output_voltage_v:g} V"
                            )

            if calculation_valid and upper.temperature is not None:
                lower = requirement.lower_resistor
                assert lower.temperature is not None
                try:
                    upper_minimum, upper_maximum = resistor_worst_case_range(
                        nominal_values[upper.reference],
                        upper.maximum_tolerance_percent or 0.0,
                        upper.temperature.maximum_absolute_temperature_coefficient_ppm_per_c,
                        upper.temperature.minimum_resistor_temperature_c,
                        upper.temperature.maximum_resistor_temperature_c,
                        upper.temperature.reference_temperature_c,
                    )
                    lower_minimum, lower_maximum = resistor_worst_case_range(
                        nominal_values[lower.reference],
                        lower.maximum_tolerance_percent or 0.0,
                        lower.temperature.maximum_absolute_temperature_coefficient_ppm_per_c,
                        lower.temperature.minimum_resistor_temperature_c,
                        lower.temperature.maximum_resistor_temperature_c,
                        lower.temperature.reference_temperature_c,
                    )
                    temperature_minimum, temperature_maximum = (
                        divider_feedback_output_temperature_range(
                            requirement.minimum_feedback_reference_voltage_v,
                            requirement.maximum_feedback_reference_voltage_v,
                            upper_minimum,
                            upper_maximum,
                            lower_minimum,
                            lower_maximum,
                        )
                    )
                except (OverflowError, ValueError):
                    calculation_valid = False
                    issues.append(
                        "Calculated resistor temperature-corner output range exceeds the "
                        "supported finite numeric range"
                    )
                else:
                    if not math.isfinite(temperature_minimum) or not math.isfinite(
                        temperature_maximum
                    ):
                        calculation_valid = False
                        issues.append(
                            "Calculated resistor temperature-corner output range exceeds the "
                            "supported finite numeric range"
                        )
                    else:
                        calculated_temperature_minimum = temperature_minimum
                        calculated_temperature_maximum = temperature_maximum
                        if (
                            temperature_minimum < requirement.minimum_target_output_voltage_v
                            or temperature_maximum > requirement.maximum_target_output_voltage_v
                        ):
                            issues.append(
                                "Calculated resistor operating-corner output range "
                                f"{temperature_minimum:g}–{temperature_maximum:g} V is outside "
                                "authored target "
                                f"{requirement.minimum_target_output_voltage_v:g}–"
                                f"{requirement.maximum_target_output_voltage_v:g} V"
                            )

    value_out_of_range = any("authored nominal range" in issue for issue in issues)
    output_out_of_range = any("outside authored target" in issue for issue in issues)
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
        feedback_reference_minimum_v=requirement.minimum_feedback_reference_voltage_v,
        feedback_reference_maximum_v=requirement.maximum_feedback_reference_voltage_v,
        target_output_minimum_v=requirement.minimum_target_output_voltage_v,
        target_output_maximum_v=requirement.maximum_target_output_voltage_v,
        nominal_resistance_ohms=nominal_values,
        maximum_tolerance_percent={
            resistor.reference: resistor.maximum_tolerance_percent
            for resistor in (requirement.upper_resistor, requirement.lower_resistor)
            if resistor.maximum_tolerance_percent is not None
        },
        tolerance_basis={
            resistor.reference: resistor.tolerance_basis
            for resistor in (requirement.upper_resistor, requirement.lower_resistor)
            if resistor.tolerance_basis is not None
        },
        resistor_temperature_requirements={
            resistor.reference: resistor.temperature
            for resistor in (requirement.upper_resistor, requirement.lower_resistor)
            if resistor.temperature is not None
        },
        calculated_output_minimum_v=calculated_minimum,
        calculated_output_maximum_v=calculated_maximum,
        calculated_tolerance_output_minimum_v=calculated_tolerance_minimum,
        calculated_tolerance_output_maximum_v=calculated_tolerance_maximum,
        calculated_temperature_corner_output_minimum_v=calculated_temperature_minimum,
        calculated_temperature_corner_output_maximum_v=calculated_temperature_maximum,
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
    pin_evidence = netlist_pin_evidence_index(observed)
    dnp_references = {reference.casefold() for reference in observed.dnp_components}
    entries = tuple(
        _entry(requirement, observed, pin_evidence, dnp_references)
        for requirement in specification.regulators
    )
    status = "INCOMPLETE" if any(entry.status == "INCOMPLETE" for entry in entries) else "COMPLETE"
    return RegulatorFeedbackCoverageReport(
        status=status,
        map_sha256=component_map_sha256(specification),
        netlist_sha256=netlist_sha256,
        entries=entries,
    )
