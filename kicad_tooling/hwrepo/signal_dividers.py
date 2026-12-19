"""Source-bound checks for explicitly mapped single-ended signal dividers."""

from __future__ import annotations

import math
from collections.abc import Mapping
from collections.abc import Set as AbstractSet
from decimal import Decimal
from fractions import Fraction

from .casefold_mapping_lookup import lookup_unique_casefold
from .component_source_identity import component_identity_issues
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import netlist_pin_net_index
from .resistor_inventory import unparsed_resistors_on_net
from .resistor_paths import direct_resistors, resistance_decimal_ohms
from .signal_divider_acquisition import bounded_divider_acquisition
from .signal_divider_capacitors import unmodeled_divider_capacitors
from .signal_divider_clamp import append_divider_clamp_result
from .signal_divider_faults import SignalDividerFaultResult, bounded_divider_faults
from .signal_divider_lower_clamp_check import add_lower_clamp
from .signal_divider_models import (
    SignalDividerCoverageEntry,
    SignalDividerCoverageReport,
    SignalDividerMap,
    SignalDividerRequirement,
)
from .signal_divider_peer_loads import unmodeled_divider_peers
from .signal_divider_pin_evidence import divider_pin_evidence
from .signal_divider_power import evaluate_divider_power
from .signal_divider_source_load import bounded_divider_source_load
from .signal_divider_voltage import evaluate_divider_voltage
from .voltage_divider_math import divider_maximum_driving_resistance, loaded_divider_exact_range


def evaluate_signal_divider_requirement(
    requirement: SignalDividerRequirement,
    observed: NetlistContract,
    pins_by_net: Mapping[str, AbstractSet[str]],
    dnp_references: AbstractSet[str],
) -> SignalDividerCoverageEntry:
    issues: list[str] = []
    component_requirements = (
        (
            requirement.receiver_reference,
            requirement.expected_receiver_value,
            requirement.expected_receiver_symbol,
            requirement.expected_receiver_footprint,
        ),
        *(
            (item.reference, None, item.expected_symbol, item.expected_footprint)
            for item in (requirement.upper_resistor, requirement.lower_resistor)
        ),
    )
    identity_valid = True
    for reference, expected_value, symbol, footprint in component_requirements:
        identity_issues = component_identity_issues(
            observed, reference, expected_value, symbol, footprint
        )
        issues.extend(identity_issues)
        identity_valid = not identity_issues and identity_valid

    references = (
        requirement.receiver_reference,
        requirement.upper_resistor.reference,
        requirement.lower_resistor.reference,
    )
    dnp = tuple(reference for reference in references if reference.casefold() in dnp_references)
    if dnp:
        issues.append("Mapped signal-divider components are not fitted: " + ", ".join(dnp))
        identity_valid = False
    mapped_pins = (
        requirement.receiver_pin,
        requirement.upper_resistor.outer_pin,
        requirement.upper_resistor.divider_pin,
        requirement.lower_resistor.divider_pin,
        requirement.lower_resistor.outer_pin,
    )
    observed_pin_nets, pin_issues = divider_pin_evidence(mapped_pins, observed, pins_by_net)
    issues.extend(pin_issues)
    pins_valid = not pin_issues

    receiver_function = lookup_unique_casefold(observed.pin_functions, requirement.receiver_pin)
    if receiver_function is None:
        issues.append(f"{requirement.receiver_pin} has no native symbol pin function")
        pins_valid = False
    elif (
        receiver_function.strip().casefold()
        != requirement.expected_receiver_pin_function.strip().casefold()
    ):
        issues.append(
            f"{requirement.receiver_pin} function is {receiver_function}; expected "
            f"{requirement.expected_receiver_pin_function}"
        )
        pins_valid = False
    receiver_electrical_type = lookup_unique_casefold(
        observed.pin_electrical_types, requirement.receiver_pin
    )
    if receiver_electrical_type is None:
        issues.append(f"{requirement.receiver_pin} has no native electrical type")
        pins_valid = False
    elif receiver_electrical_type.casefold() != requirement.expected_receiver_electrical_type:
        issues.append(
            f"{requirement.receiver_pin} electrical type is {receiver_electrical_type}; expected "
            f"{requirement.expected_receiver_electrical_type}"
        )
        pins_valid = False
    expected_nets = (
        (requirement.receiver_pin, requirement.input_net, "receiver input"),
        (requirement.upper_resistor.outer_pin, requirement.source_net, "upper-resistor source"),
        (requirement.upper_resistor.divider_pin, requirement.input_net, "upper-resistor tap"),
        (requirement.lower_resistor.divider_pin, requirement.input_net, "lower-resistor tap"),
        (
            requirement.lower_resistor.outer_pin,
            requirement.reference_net,
            "lower-resistor reference",
        ),
    )
    nets_valid = True
    for pin, expected_net, role in expected_nets:
        actual = observed_pin_nets[pin]
        if actual != (expected_net,):
            issues.append(
                f"{role} pin {pin} is on {', '.join(actual) or 'unconnected'}; "
                f"expected {expected_net}"
            )
            nets_valid = False
    mapped_resistors = {
        requirement.upper_resistor.reference.casefold(),
        requirement.lower_resistor.reference.casefold(),
    }
    extra_input_resistors = tuple(
        item.reference
        for item in direct_resistors(observed, include_zero_ohm=True, include_device_r_symbol=True)
        if item.reference.casefold() not in mapped_resistors
        and requirement.input_net.casefold()
        in (item.first_net.casefold(), item.second_net.casefold())
    )
    if extra_input_resistors:
        issues.append(
            "Unmapped fitted resistors touch the divider input net and may load its nominal "
            "voltage: " + ", ".join(extra_input_resistors)
        )
        nets_valid = False
    unknown_input_resistors = tuple(
        reference
        for reference in unparsed_resistors_on_net(observed, requirement.input_net)
        if reference.casefold() not in mapped_resistors
    )
    if unknown_input_resistors:
        issues.append(
            "Unmapped fitted resistors with unsupported values touch the divider input: "
            + ", ".join(unknown_input_resistors)
        )
        nets_valid = False
    extra_peers = unmodeled_divider_peers(requirement, observed, pins_by_net)
    if extra_peers:
        issues.append(
            "Additional fitted tap peers have active or unknown electrical types; "
            "their loading is outside the mapped receiver model: " + ", ".join(extra_peers)
        )
        nets_valid = False
    unmodeled_capacitors = (
        unmodeled_divider_capacitors(requirement.input_net, observed, pins_by_net)
        if requirement.acquisition_budget is not None
        else ()
    )
    if unmodeled_capacitors:
        issues.append(
            "Unmodeled fitted capacitors touch the divider input; acquisition model "
            "does not cover their effect: " + ", ".join(unmodeled_capacitors)
        )
        nets_valid = False
    nominal_values: dict[str, float] = {}
    exact_values: dict[str, Decimal] = {}
    tolerance_percents: dict[str, float] = {}
    tolerance_bases: dict[str, str] = {}
    values_valid = True
    value_out_of_range = False
    for resistor in (requirement.upper_resistor, requirement.lower_resistor):
        if resistor.maximum_tolerance_percent is not None and resistor.tolerance_basis is not None:
            tolerance_percents[resistor.reference] = resistor.maximum_tolerance_percent
            tolerance_bases[resistor.reference] = resistor.tolerance_basis
        component = lookup_unique_casefold(observed.components, resistor.reference)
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
            value_out_of_range = True
    calculated_minimum: float | None = None
    calculated_maximum: float | None = None
    calculated_tolerance_minimum: float | None = None
    calculated_tolerance_maximum: float | None = None
    calculated_upper_power: float | None = None
    calculated_lower_power: float | None = None
    calculated_upper_voltage: float | None = None
    calculated_lower_voltage: float | None = None
    source_load: tuple[float, float] | None = None
    fault_results: tuple[SignalDividerFaultResult, ...] = ()
    calculated_clamp_current: float | None = None
    calculated_lower_clamp: float | None = None
    calculated_acquisition_ns: float | None = None
    calculated_driving_maximum: float | None = None
    calculated_loaded_minimum: float | None = None
    calculated_loaded_maximum: float | None = None
    calculation_valid = True
    if identity_valid and pins_valid and nets_valid and values_valid and len(nominal_values) == 2:
        try:
            nominal_low, nominal_high = loaded_divider_exact_range(
                requirement.minimum_source_voltage_v,
                requirement.maximum_source_voltage_v,
                exact_values[requirement.upper_resistor.reference],
                exact_values[requirement.lower_resistor.reference],
                0,
                0,
                0,
                0,
            )
            calculated_minimum = float(nominal_low)
            calculated_maximum = float(nominal_high)
        except (OverflowError, ValueError):
            calculation_valid = False
        else:
            if not (math.isfinite(calculated_minimum) and math.isfinite(calculated_maximum)):
                calculation_valid = False
            elif (
                requirement.input_current is None
                and requirement.source_resistance is None
                and (
                    nominal_low < Fraction(str(requirement.minimum_input_voltage_v))
                    or nominal_high > Fraction(str(requirement.maximum_input_voltage_v))
                )
            ):
                issues.append(
                    f"Calculated nominal input range {calculated_minimum:g}–"
                    f"{calculated_maximum:g} V is outside authored target "
                    f"{requirement.minimum_input_voltage_v:g}–"
                    f"{requirement.maximum_input_voltage_v:g} V"
                )
            if tolerance_percents:
                try:
                    tolerance_low, tolerance_high = loaded_divider_exact_range(
                        requirement.minimum_source_voltage_v,
                        requirement.maximum_source_voltage_v,
                        exact_values[requirement.upper_resistor.reference],
                        exact_values[requirement.lower_resistor.reference],
                        tolerance_percents[requirement.upper_resistor.reference],
                        tolerance_percents[requirement.lower_resistor.reference],
                        0,
                        0,
                    )
                    calculated_tolerance_minimum = float(tolerance_low)
                    calculated_tolerance_maximum = float(tolerance_high)
                    if not (
                        math.isfinite(calculated_tolerance_minimum)
                        and math.isfinite(calculated_tolerance_maximum)
                    ):
                        raise ValueError("Nonfinite divider tolerance result")
                except (KeyError, OverflowError, ValueError):
                    calculation_valid = False
                else:
                    if (
                        requirement.input_current is None
                        and requirement.source_resistance is None
                        and (
                            tolerance_low < Fraction(str(requirement.minimum_input_voltage_v))
                            or tolerance_high > Fraction(str(requirement.maximum_input_voltage_v))
                        )
                    ):
                        issues.append(
                            "Calculated worst-case tolerance input range "
                            f"{calculated_tolerance_minimum:g}–"
                            f"{calculated_tolerance_maximum:g} V is outside authored target "
                            f"{requirement.minimum_input_voltage_v:g}–"
                            f"{requirement.maximum_input_voltage_v:g} V"
                        )
        if requirement.input_current is not None or requirement.source_resistance is not None:
            current = requirement.input_current
            source_resistance = requirement.source_resistance
            try:
                exact_low, exact_high = loaded_divider_exact_range(
                    requirement.minimum_source_voltage_v,
                    requirement.maximum_source_voltage_v,
                    exact_values[requirement.upper_resistor.reference],
                    exact_values[requirement.lower_resistor.reference],
                    tolerance_percents.get(requirement.upper_resistor.reference, 0),
                    tolerance_percents.get(requirement.lower_resistor.reference, 0),
                    0 if current is None else current.minimum_a,
                    0 if current is None else current.maximum_a,
                    0 if source_resistance is None else source_resistance.minimum_ohms,
                    0 if source_resistance is None else source_resistance.maximum_ohms,
                )
                loaded_low, loaded_high = float(exact_low), float(exact_high)
                if not math.isfinite(loaded_low) or not math.isfinite(loaded_high):
                    raise ValueError("Nonfinite loaded divider result")
                calculated_loaded_minimum, calculated_loaded_maximum = loaded_low, loaded_high
            except (OverflowError, ValueError):
                calculation_valid = False
            else:
                if exact_low < Fraction(
                    str(requirement.minimum_input_voltage_v)
                ) or exact_high > Fraction(str(requirement.maximum_input_voltage_v)):
                    issues.append(
                        f"Calculated loaded input range {loaded_low:g}–{loaded_high:g} V "
                        f"is outside authored target {requirement.minimum_input_voltage_v:g}–"
                        f"{requirement.maximum_input_voltage_v:g} V"
                    )
        if (
            (
                requirement.driving_resistance is not None
                or requirement.acquisition_budget is not None
            )
            and requirement.source_resistance is not None
            and identity_valid
            and pins_valid
            and nets_valid
            and values_valid
        ):
            try:
                driving_exact = divider_maximum_driving_resistance(
                    exact_values[requirement.upper_resistor.reference],
                    exact_values[requirement.lower_resistor.reference],
                    tolerance_percents.get(requirement.upper_resistor.reference, 0),
                    tolerance_percents.get(requirement.lower_resistor.reference, 0),
                    requirement.source_resistance.maximum_ohms,
                )
                calculated_driving_maximum = float(driving_exact)
                if not math.isfinite(calculated_driving_maximum) or calculated_driving_maximum <= 0:
                    raise ValueError("Unsupported driving resistance")
            except (OverflowError, ValueError):
                calculation_valid = False
                calculated_driving_maximum = None
            else:
                if requirement.driving_resistance is not None and driving_exact > Fraction(
                    str(requirement.driving_resistance.maximum_ohms)
                ):
                    issues.append(
                        f"Calculated maximum driving resistance {calculated_driving_maximum:g} Ω "
                        f"exceeds authored target {requirement.driving_resistance.maximum_ohms:g} Ω"
                    )
                if requirement.acquisition_budget is not None:
                    calculated_acquisition_ns, acquisition_issue, acquisition_valid = (
                        bounded_divider_acquisition(driving_exact, requirement.acquisition_budget)
                    )
                    calculation_valid = calculation_valid and acquisition_valid
                    if acquisition_issue is not None:
                        issues.append(acquisition_issue)
        source_load, source_issue, source_valid = bounded_divider_source_load(
            requirement, exact_values, tolerance_percents
        )
        calculation_valid = calculation_valid and source_valid
        if source_issue is not None:
            issues.append(source_issue)
        fault_results, fault_issues, fault_valid = bounded_divider_faults(
            requirement, exact_values, tolerance_percents
        )
        issues.extend(fault_issues)
        calculation_valid = calculation_valid and fault_valid
        calculated_clamp_current, clamp_valid = append_divider_clamp_result(
            requirement, exact_values, tolerance_percents, issues, True
        )
        calculation_valid = calculation_valid and clamp_valid
        calculated_lower_clamp, lower_valid = add_lower_clamp(
            requirement, exact_values, tolerance_percents, issues
        )
        calculation_valid = calculation_valid and lower_valid
        if (
            requirement.power_limits is not None
            and identity_valid
            and pins_valid
            and nets_valid
            and values_valid
        ):
            try:
                calculated_upper_power, calculated_lower_power, power_issues = (
                    evaluate_divider_power(requirement, exact_values, tolerance_percents)
                )
                issues.extend(power_issues)
            except (KeyError, OverflowError, ValueError):
                calculation_valid = False
        if requirement.voltage_limits is not None:
            try:
                calculated_upper_voltage, calculated_lower_voltage, voltage_issues = (
                    evaluate_divider_voltage(requirement, exact_values, tolerance_percents)
                )
                issues.extend(voltage_issues)
            except (KeyError, OverflowError, ValueError):
                calculation_valid = False
        if not calculation_valid:
            issues.append("Calculated divider output exceeds the supported finite numeric range")
    output_out_of_range = any(
        "outside authored target" in issue or "exceeds authored target" in issue for issue in issues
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
    resistor_order = (requirement.upper_resistor.reference, requirement.lower_resistor.reference)
    return SignalDividerCoverageEntry(
        id=requirement.id,
        receiver_reference=requirement.receiver_reference,
        status=status,
        source_net=requirement.source_net,
        input_net=requirement.input_net,
        reference_net=requirement.reference_net,
        nominal_resistance_ohms=nominal_values,
        nominal_resistance_decimal_ohms={key: str(value) for key, value in exact_values.items()},
        maximum_tolerance_percent=tolerance_percents,
        tolerance_basis=tolerance_bases,
        calculated_input_minimum_v=calculated_minimum,
        calculated_input_maximum_v=calculated_maximum,
        calculated_tolerance_input_minimum_v=calculated_tolerance_minimum,
        calculated_tolerance_input_maximum_v=calculated_tolerance_maximum,
        input_current=requirement.input_current,
        source_resistance=requirement.source_resistance,
        driving_resistance=requirement.driving_resistance,
        calculated_driving_resistance_maximum_ohms=(
            calculated_driving_maximum if requirement.driving_resistance is not None else None
        ),
        acquisition_budget=requirement.acquisition_budget,
        acquisition_resistor_order=resistor_order if requirement.acquisition_budget else None,
        clamp_resistor_order=resistor_order if requirement.upper_clamp is not None else None,
        dc_resistor_order=resistor_order if calculated_minimum is not None else None,
        stress_resistor_order=resistor_order
        if requirement.power_limits or requirement.voltage_limits
        else None,
        power_limits=requirement.power_limits,
        calculated_upper_power_maximum_w=calculated_upper_power,
        calculated_lower_power_maximum_w=calculated_lower_power,
        voltage_limits=requirement.voltage_limits,
        source_load_limits=requirement.source_load_limits,
        calculated_source_current_minimum_a=None if source_load is None else source_load[0],
        calculated_source_current_maximum_a=None if source_load is None else source_load[1],
        fault_limits=requirement.fault_limits,
        fault_results=fault_results,
        upper_clamp=requirement.upper_clamp,
        lower_clamp=requirement.lower_clamp,
        calculated_lower_clamp_current_a=calculated_lower_clamp,
        lower_clamp_resistor_order=resistor_order if requirement.lower_clamp is not None else None,
        calculated_upper_clamp_current_a=calculated_clamp_current,
        calculated_upper_voltage_maximum_v=calculated_upper_voltage,
        calculated_lower_voltage_maximum_v=calculated_lower_voltage,
        calculated_acquisition_required_ns=calculated_acquisition_ns,
        unmodeled_capacitors=tuple(unmodeled_capacitors),
        unmodeled_tap_peers=extra_peers,
        calculated_loaded_input_minimum_v=calculated_loaded_minimum,
        calculated_loaded_input_maximum_v=calculated_loaded_maximum,
        source_minimum_v=requirement.minimum_source_voltage_v,
        source_maximum_v=requirement.maximum_source_voltage_v,
        target_input_minimum_v=requirement.minimum_input_voltage_v,
        target_input_maximum_v=requirement.maximum_input_voltage_v,
        pin_nets=observed_pin_nets,
        basis=requirement.basis,
        issues=tuple(issues),
    )


def scan_signal_divider_map(
    specification: SignalDividerMap,
    observed: NetlistContract,
    netlist_sha256: str,
) -> SignalDividerCoverageReport:
    """Compare only explicitly authored signal dividers with native netlist evidence."""
    pins_by_net = netlist_pin_net_index(observed)
    dnp_references = {reference.casefold() for reference in observed.dnp_components}
    entries = tuple(
        evaluate_signal_divider_requirement(requirement, observed, pins_by_net, dnp_references)
        for requirement in specification.dividers
    )
    status = "INCOMPLETE" if any(entry.status == "INCOMPLETE" for entry in entries) else "COMPLETE"
    return SignalDividerCoverageReport(
        status=status,
        netlist_sha256=netlist_sha256,
        entries=entries,
    )
