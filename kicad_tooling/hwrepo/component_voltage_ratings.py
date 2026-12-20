"""Compare authored component voltage ratings against reviewed stress envelopes."""

from __future__ import annotations

from decimal import Decimal

from .capacitor_charge_bypass import charge_bypass_check
from .capacitor_discharge_bypass import discharge_bypass_check
from .capacitor_discharge_injected_stress import injected_discharge_stress_checks
from .capacitor_discharge_path import discharge_path_check
from .capacitor_discharge_stress import discharge_stress_checks
from .capacitor_discharge_time import discharge_time_check
from .capacitor_effective_scope import effective_capacitance_check
from .capacitor_endurance import endurance_checks
from .capacitor_hold_up_load_path import hold_up_load_path_checks
from .capacitor_rc_charge import rc_charge_checks
from .capacitor_rc_charge_path import rc_charge_path_check
from .capacitor_rc_charge_stress import rc_charge_stress_checks
from .capacitor_rc_loaded_source import loaded_source_peak_checks
from .capacitor_rc_loaded_stress import loaded_charge_stress_checks
from .capacitor_rc_source_checks import charge_source_limit_checks
from .capacitor_ripple_frequency_coverage import ripple_frequency_coverage_check
from .capacitor_ripple_spectrum import ripple_spectrum_check, ripple_spectrum_current_check
from .capacitor_ripple_thermal import ripple_thermal_checks
from .capacitor_ripple_voltage import ripple_voltage_checks
from .capacitor_series_sharing import series_sharing_checks
from .capacitor_stored_charge import stored_charge_check
from .capacitor_stored_energy import stored_energy_check
from .capacitor_voltage_envelope_scope import (
    ramp_voltage_envelope_check,
    rc_voltage_envelope_checks,
)
from .casefold_mapping_lookup import casefolded_unique_index
from .component_charging_checks import charging_current_check
from .component_constant_power_hold_up import constant_power_hold_up_check
from .component_constant_power_series import constant_power_series_check
from .component_hold_up_checks import hold_up_duration_check
from .component_rating_models import ComponentVoltageRatingAnalysis
from .component_ripple_current import ripple_current_check
from .component_ripple_loss import ripple_loss_check
from .component_voltage_pin_functions import rating_pin_function_checks, rating_pin_type_checks
from .component_voltage_transient_checks import voltage_transient_checks
from .electrical_report_models import ElectricalCheck
from .native_pin_evidence import exact_native_pin_assignments
from .native_pin_identity import native_pin_key
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import native_open_pins, netlist_pin_net_assignments
from .rating_utilization import rating_utilization, utilization_text


def component_voltage_rating_checks(
    spec: ComponentVoltageRatingAnalysis, observed: NetlistContract
) -> tuple[ElectricalCheck, ...]:
    """Compare ratings only when exact native component and pin evidence match."""
    pin_nets = netlist_pin_net_assignments(observed)
    reliable = exact_native_pin_assignments(observed)
    open_pins = native_open_pins(observed)

    known_pins = {
        f"{reference}.{number}".casefold()
        for reference, numbers in observed.component_pin_numbers.items()
        for number in numbers
    }
    known_pins.update(pin.casefold() for pin in observed.pin_functions)
    known_pins.update(pin.casefold() for pins in observed.nets.values() for pin in pins)
    components = casefolded_unique_index(observed.components)
    symbols = casefolded_unique_index(observed.component_symbols)
    inventories = casefolded_unique_index(observed.component_pin_numbers)
    pin_numbers = {
        reference: set(numbers)
        for reference, numbers in inventories.items()
        if len(set(numbers)) == len(numbers)
    }
    dnp = {reference.casefold() for reference in observed.dnp_components}

    checks: list[ElectricalCheck] = []
    verified: set[str] = set()
    for requirement in spec.requirements:
        base = f"component-voltage-rating/{requirement.id}"
        reference_key = requirement.reference.casefold()
        component = components.get(reference_key)
        identity_issues: list[str] = []
        if component is None:
            identity_issues.append(f"{requirement.reference} is absent from the native netlist")
        else:
            if reference_key in dnp:
                identity_issues.append(f"{requirement.reference} is marked DNP")
            actual_symbol = symbols.get(reference_key)
            if actual_symbol != requirement.expected_symbol:
                identity_issues.append(
                    f"symbol is {actual_symbol or 'unknown'}; expected {requirement.expected_symbol}"
                )
            if component.footprint != requirement.expected_footprint:
                identity_issues.append(
                    f"footprint is {component.footprint or 'empty'}; "
                    f"expected {requirement.expected_footprint}"
                )
            if component.part_id != requirement.expected_part_id:
                identity_issues.append(
                    f"PART_ID is {component.part_id or 'missing'}; "
                    f"expected {requirement.expected_part_id}"
                )
            expected_numbers = {native_pin_key(pin)[1] for pin in requirement.pins}
            actual_numbers = pin_numbers.get(reference_key)
            if actual_numbers != expected_numbers:
                identity_issues.append(
                    f"native pin inventory is {', '.join(sorted(actual_numbers or ())) or 'unknown'}; "
                    f"expected {', '.join(sorted(expected_numbers))}"
                )
        identity_ok = not identity_issues
        checks.append(
            ElectricalCheck(
                id=f"{base}/identity",
                status="PASS" if identity_ok else "FAIL",
                detail=(
                    f"{requirement.reference} matches the reviewed symbol, footprint, part ID, "
                    "population, and two-pin inventory."
                    if identity_ok
                    else f"{requirement.reference}: {'; '.join(identity_issues)}."
                ),
            )
        )

        pins_ok = True
        for index, (pin, expected_net) in enumerate(
            zip(requirement.pins, requirement.nets, strict=True), start=1
        ):
            pin_key = pin.casefold()
            actual_nets = pin_nets.get(pin_key, ())
            if pin_key in open_pins:
                detail = f"{pin} is explicitly unconnected in native evidence"
                pin_ok = False
            elif pin_key not in known_pins:
                detail = f"{pin} is absent from the native symbol pin inventory"
                pin_ok = False
            elif actual_nets != (expected_net,):
                assigned = ", ".join(sorted(actual_nets)) if actual_nets else "unconnected"
                detail = f"{pin} is assigned to {assigned}; expected {expected_net}"
                pin_ok = False
            elif reliable.get(native_pin_key(pin)) != expected_net:
                detail = f"{pin} native assignment is ambiguous or unverified"
                pin_ok = False
            else:
                detail = f"{pin} is assigned to the reviewed net {expected_net}"
                pin_ok = True
            pins_ok = pins_ok and pin_ok
            checks.append(
                ElectricalCheck(
                    id=f"{base}/pin-{index}",
                    status="PASS" if pin_ok else "FAIL",
                    detail=detail,
                )
            )

        function_checks = (
            *rating_pin_function_checks(requirement, observed, base),
            *rating_pin_type_checks(requirement, observed, base),
        )
        checks.extend(function_checks)
        pins_ok = pins_ok and all(check.status == "PASS" for check in function_checks)
        effective_scope = effective_capacitance_check(
            requirement, observed, base, identity_ok and pins_ok
        )
        if effective_scope is not None:
            checks.append(effective_scope)
        calculation_ok = (
            identity_ok
            and pins_ok
            and (effective_scope is None or effective_scope.status == "PASS")
        )
        if calculation_ok:
            verified.add(requirement.id.casefold())
        if identity_ok and pins_ok:
            utilization, passed = rating_utilization(
                requirement.maximum_expected_voltage_v,
                requirement.rated_working_voltage_v,
                requirement.maximum_utilization_fraction,
            )
            checks.append(
                ElectricalCheck(
                    id=f"{base}/utilization",
                    status="PASS" if passed else "FAIL",
                    detail=(
                        f"{requirement.maximum_expected_voltage_v:g} V maximum expected stress "
                        f"uses {utilization_text(utilization)} of the {requirement.rated_working_voltage_v:g} V "
                        f"working rating; project limit is "
                        f"{requirement.maximum_utilization_fraction:.6g}. "
                        f"Rating: {requirement.rating_source} ({requirement.rating_conditions}). "
                        f"Stress basis: {requirement.stress_basis}."
                    ),
                    observed=utilization,
                    unit="fraction",
                )
            )
        else:
            checks.append(
                ElectricalCheck(
                    id=f"{base}/utilization",
                    status="NOT_APPLICABLE",
                    detail=(
                        "Voltage utilization was not compared because the exact native component "
                        "identity or pin/net map does not match the reviewed requirement."
                    ),
                )
            )
        derated = requirement.derated_allowable_voltage_v
        if derated is not None:
            if identity_ok and pins_ok:
                utilization, passed = rating_utilization(
                    requirement.maximum_expected_voltage_v,
                    derated,
                    requirement.maximum_utilization_fraction,
                )
                checks.append(
                    ElectricalCheck(
                        id=f"{base}/derated-utilization",
                        status="PASS" if passed else "FAIL",
                        detail=(
                            f"{requirement.maximum_expected_voltage_v:g} V stress uses "
                            f"{utilization_text(utilization)} of {derated:g} V reviewed derated "
                            f"allowance; limit {requirement.maximum_utilization_fraction:g}. "
                            f"Derating basis: {requirement.voltage_derating_basis}."
                        ),
                        observed=utilization,
                        unit="fraction",
                    )
                )
            else:
                checks.append(
                    ElectricalCheck(
                        id=f"{base}/derated-utilization",
                        status="NOT_APPLICABLE",
                        detail="Derated voltage was not compared because native identity or pin/net evidence differs.",
                    )
                )
        reverse_stress = requirement.maximum_expected_reverse_voltage_v
        reverse_allowance = requirement.allowable_reverse_voltage_v
        if reverse_stress is not None and reverse_allowance is not None:
            if identity_ok and pins_ok:
                reverse_ok = Decimal(str(reverse_stress)) <= Decimal(str(reverse_allowance))
                checks.append(
                    ElectricalCheck(
                        id=f"{base}/reverse-voltage",
                        status="PASS" if reverse_ok else "FAIL",
                        detail=(
                            f"{reverse_stress:g} V maximum expected reverse stress; "
                            f"{reverse_allowance:g} V allowable. "
                            f"Basis: {requirement.reverse_voltage_basis}."
                        ),
                        observed=reverse_stress,
                        unit="V",
                    )
                )
            else:
                checks.append(
                    ElectricalCheck(
                        id=f"{base}/reverse-voltage",
                        status="NOT_APPLICABLE",
                        detail="Reverse voltage was not compared because native identity or pin/net evidence differs.",
                    )
                )
        charge_path = rc_charge_path_check(requirement, observed, base)
        if charge_path is not None:
            checks.append(charge_path)
        charge_bypass = charge_bypass_check(
            requirement,
            observed,
            base,
            calculation_ok and charge_path is not None and charge_path.status == "PASS",
        )
        if charge_bypass is not None:
            checks.append(charge_bypass)
        charge_evidence_ok = (
            calculation_ok
            and (charge_path is None or charge_path.status == "PASS")
            and (charge_bypass is None or charge_bypass.status == "PASS")
        )
        checks.extend(
            rc_charge_checks(
                requirement,
                base,
                charge_evidence_ok,
            )
        )
        checks.extend(
            rc_charge_stress_checks(
                requirement,
                base,
                charge_evidence_ok,
            )
        )
        checks.extend(loaded_charge_stress_checks(requirement, base, charge_evidence_ok))
        if requirement.rc_charge is not None:
            checks.extend(
                charge_source_limit_checks(requirement.rc_charge, base, charge_evidence_ok)
            )
            checks.extend(
                loaded_source_peak_checks(requirement.rc_charge, base, charge_evidence_ok)
            )
        path = discharge_path_check(requirement, observed, base)
        if path is not None:
            checks.append(path)
        discharge_path_ok = calculation_ok and (path is None or path.status == "PASS")
        discharge_bypass = discharge_bypass_check(requirement, observed, base, discharge_path_ok)
        if discharge_bypass is not None:
            checks.append(discharge_bypass)
        discharge_evidence_ok = discharge_path_ok and (
            discharge_bypass is None or discharge_bypass.status == "PASS"
        )
        checks.extend(
            rc_voltage_envelope_checks(
                requirement,
                base,
                calculation_ok,
                discharge_evidence_matches=discharge_evidence_ok,
            )
        )
        ramp_envelope = ramp_voltage_envelope_check(requirement, base, calculation_ok)
        if ramp_envelope is not None:
            checks.append(ramp_envelope)
        discharge = discharge_time_check(requirement, base, discharge_evidence_ok)
        if discharge is not None:
            checks.append(discharge)
        checks.extend(
            discharge_stress_checks(
                requirement,
                base,
                discharge_evidence_ok,
            )
        )
        checks.extend(injected_discharge_stress_checks(requirement, base, discharge_evidence_ok))
        charge = stored_charge_check(requirement, base, calculation_ok)
        if charge is not None:
            checks.append(charge)
        energy = stored_energy_check(requirement, base, calculation_ok)
        if energy is not None:
            checks.append(energy)
        ripple = ripple_current_check(requirement, base, identity_ok and pins_ok)
        if ripple is not None:
            checks.append(ripple)
        frequency_coverage = ripple_frequency_coverage_check(
            requirement, base, identity_ok and pins_ok
        )
        if frequency_coverage is not None:
            checks.append(frequency_coverage)
        spectrum_applicable = (
            identity_ok
            and pins_ok
            and (frequency_coverage is None or frequency_coverage.status == "PASS")
        )
        spectrum = ripple_spectrum_check(requirement, base, spectrum_applicable)
        if spectrum is not None:
            checks.append(spectrum)
        spectrum_current = ripple_spectrum_current_check(requirement, base, spectrum_applicable)
        if spectrum_current is not None:
            checks.append(spectrum_current)
        checks.extend(ripple_thermal_checks(requirement, base, spectrum_applicable))
        checks.extend(ripple_voltage_checks(requirement, base, spectrum_applicable))
        checks.extend(endurance_checks(requirement, base, spectrum_applicable))
        loss = ripple_loss_check(requirement, base, identity_ok and pins_ok)
        if loss is not None:
            checks.append(loss)
        checks.extend(voltage_transient_checks(requirement, base, identity_ok and pins_ok))
        charging = charging_current_check(requirement, base, calculation_ok)
        if charging is not None:
            checks.append(charging)
        load_paths = hold_up_load_path_checks(requirement, observed, base)
        checks.extend(load_paths)
        load_status = {c.id.rsplit("/", 1)[-1]: c.status for c in load_paths}
        hold_up = hold_up_duration_check(
            requirement,
            base,
            calculation_ok and load_status.get("hold-up-load-path", "PASS") == "PASS",
        )
        if hold_up is not None:
            checks.append(hold_up)
        constant_power_ok = (
            calculation_ok and load_status.get("constant-power-load-path", "PASS") == "PASS"
        )
        constant_power = constant_power_hold_up_check(requirement, base, constant_power_ok)
        if constant_power is not None:
            checks.append(constant_power)
        series = constant_power_series_check(requirement, base, constant_power_ok)
        if series is not None:
            checks.append(series)
    checks.extend(series_sharing_checks(spec, verified, observed))
    return tuple(checks)
