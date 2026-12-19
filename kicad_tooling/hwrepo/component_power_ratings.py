"""Compare authored component power ratings against reviewed dissipation limits."""

from __future__ import annotations

from .casefold_mapping_lookup import casefolded_unique_index
from .component_derating_thermal_link import derating_thermal_link_check
from .component_power_derating import component_power_derating_checks
from .component_pulse_average import pulse_average_check
from .component_pulse_budget import component_pulse_checks
from .component_rating_models import ComponentPowerRatingAnalysis
from .component_resistive_stress import resistive_stress_check
from .component_resistor_voltage import resistor_voltage_checks
from .component_thermal_budget import component_thermal_check
from .component_transient_thermal import transient_thermal_checks
from .component_voltage_pin_functions import rating_pin_function_checks, rating_pin_type_checks
from .electrical_report_models import ElectricalCheck
from .fuse_bypass import fuse_bypass_check
from .fuse_clearing import fuse_clearing_checks
from .fuse_clearing_time import fuse_clearing_time_checks
from .fuse_interrupting import fuse_interrupting_checks
from .fuse_selectivity import fuse_selectivity_checks
from .fuse_startup import fuse_startup_checks
from .fuse_upstream_bypass import upstream_fuse_bypass_check
from .native_pin_evidence import reliable_native_pin_assignments
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import native_open_pins, netlist_pin_net_assignments
from .rating_utilization import rating_utilization, utilization_text


def component_power_rating_checks(
    spec: ComponentPowerRatingAnalysis, observed: NetlistContract
) -> tuple[ElectricalCheck, ...]:
    """Compare ratings only when exact native component and pin evidence match."""
    reliable = reliable_native_pin_assignments(observed, exact_net_names=True)
    pin_nets = netlist_pin_net_assignments(observed)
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
        reference: {number.casefold() for number in numbers}
        for reference, numbers in inventories.items()
        if len({number.casefold() for number in numbers}) == len(numbers)
    }
    dnp = {reference.casefold() for reference in observed.dnp_components}

    checks: list[ElectricalCheck] = []
    for requirement in spec.requirements:
        base = f"component-power-rating/{requirement.id}"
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
            expected_numbers = {
                pin.rsplit(".", maxsplit=1)[1].casefold() for pin in requirement.pins
            }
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
            elif reliable.get(pin_key) != expected_net:
                detail = f"{pin} has incomplete or inconsistent native connectivity evidence"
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
        if identity_ok and pins_ok:
            utilization, passed = rating_utilization(
                requirement.maximum_expected_power_w,
                requirement.derated_allowable_power_w,
                requirement.maximum_utilization_fraction,
            )
            checks.append(
                ElectricalCheck(
                    id=f"{base}/utilization",
                    status="PASS" if passed else "FAIL",
                    detail=(
                        f"{requirement.maximum_expected_power_w:g} W maximum expected dissipation "
                        f"uses {utilization_text(utilization)} of the {requirement.derated_allowable_power_w:g} W "
                        f"reviewed allowable power; project limit is "
                        f"{requirement.maximum_utilization_fraction:.6g}. "
                        f"Source rating: {requirement.rated_power_w:g} W from "
                        f"{requirement.rating_source} ({requirement.rating_conditions}). "
                        f"Derating basis: {requirement.derating_basis}. "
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
                        "Power utilization was not compared because the exact native component "
                        "identity or pin/net map does not match the reviewed requirement."
                    ),
                )
            )
        checks.extend(fuse_interrupting_checks(requirement, base, identity_ok and pins_ok))
        checks.extend(component_power_derating_checks(requirement, base, identity_ok and pins_ok))
        thermal_link = derating_thermal_link_check(requirement, base, identity_ok and pins_ok)
        if thermal_link is not None:
            checks.append(thermal_link)
        checks.extend(resistor_voltage_checks(requirement, base, identity_ok and pins_ok))
        checks.extend(transient_thermal_checks(requirement, base, identity_ok and pins_ok))
        checks.extend(fuse_clearing_time_checks(requirement, base, identity_ok and pins_ok))
        checks.extend(fuse_clearing_checks(requirement, base, identity_ok and pins_ok))
        checks.extend(fuse_startup_checks(requirement, base, identity_ok and pins_ok))
        checks.extend(fuse_selectivity_checks(requirement, observed, base, identity_ok and pins_ok))
        bypass = fuse_bypass_check(requirement, observed, base, identity_ok and pins_ok)
        if bypass is not None:
            checks.append(bypass)
        upstream_bypass = upstream_fuse_bypass_check(
            requirement, observed, base, identity_ok and pins_ok
        )
        if upstream_bypass is not None:
            checks.append(upstream_bypass)
        thermal = component_thermal_check(requirement, base, identity_ok and pins_ok)
        if thermal is not None:
            checks.append(thermal)
        resistive = resistive_stress_check(requirement, base, identity_ok and pins_ok)
        if resistive is not None:
            checks.append(resistive)
        checks.extend(component_pulse_checks(requirement, base, identity_ok and pins_ok))
        average = pulse_average_check(requirement, base, identity_ok and pins_ok)
        if average is not None:
            checks.append(average)
    return tuple(checks)
