"""Compare project-authored per-contact current with exact connector ratings."""

from __future__ import annotations

from .casefold_mapping_lookup import casefolded_unique_index
from .component_rating_models import ComponentPowerRatingAnalysis
from .connector_contact_group_ratings import contact_group_checks
from .connector_contact_loss import connector_contact_loss_check
from .connector_contact_pulse import connector_contact_pulse_checks
from .connector_contact_pulse_loss import connector_pulse_loss_checks
from .connector_contact_rating_models import ConnectorContactRatingAnalysis
from .connector_contact_repetition import connector_contact_repetition_checks
from .connector_contact_thermal import (
    connector_contact_thermal_check,
    connector_thermal_ambient_coverage,
)
from .connector_contact_voltage import connector_contact_voltage_check
from .connector_current_derating import connector_current_derating_checks
from .connector_derating_thermal_link import connector_derating_thermal_link
from .connector_fuse_peak import connector_fuse_peak_check
from .connector_fuse_withstand import connector_fuse_duration_check, connector_fuse_withstand_check
from .connector_loaded_contact_checks import loaded_contact_checks
from .connector_loop_loss import connector_loop_loss_checks
from .connector_periodic_thermal import connector_periodic_thermal_checks
from .connector_pulse_thermal import connector_pulse_thermal_checks
from .connector_rating_inventory import rating_inventory_issues
from .connector_thermal_initial import connector_initial_temperature_check
from .electrical_report_models import ElectricalCheck
from .native_pin_evidence import exact_native_pin_assignments
from .native_pin_identity import native_pin_key
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import native_open_pins, netlist_pin_net_assignments
from .pin_relationship_functions import pin_electrical_type_issues
from .rating_utilization import rating_utilization, utilization_text


def connector_contact_rating_checks(
    spec: ConnectorContactRatingAnalysis,
    observed: NetlistContract,
    fuse_requirements: ComponentPowerRatingAnalysis | None = None,
) -> tuple[ElectricalCheck, ...]:
    """Check contact current only when native identity and pin mapping match."""
    pin_nets = netlist_pin_net_assignments(observed)
    reliable = exact_native_pin_assignments(observed)
    open_pins = native_open_pins(observed)

    pin_functions = {
        pin: function.casefold()
        for pin, function in casefolded_unique_index(observed.pin_functions).items()
    }
    known_pins = {
        f"{reference}.{number}".casefold()
        for reference, numbers in observed.component_pin_numbers.items()
        for number in numbers
    }
    known_pins.update(pin.casefold() for pin in observed.pin_functions)
    known_pins.update(pin.casefold() for pins in observed.nets.values() for pin in pins)
    components = casefolded_unique_index(observed.components)
    symbols = casefolded_unique_index(observed.component_symbols)
    pin_numbers = {
        reference: set(numbers)
        for reference, numbers in casefolded_unique_index(observed.component_pin_numbers).items()
        if len({number.casefold() for number in numbers}) == len(numbers)
    }
    dnp = {reference.casefold() for reference in observed.dnp_components}

    checks: list[ElectricalCheck] = []
    for requirement in spec.requirements:
        base = f"connector-contact-rating/{requirement.id}"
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
            expected_numbers = set(requirement.native_pin_numbers)
            actual_numbers = pin_numbers.get(reference_key)
            if actual_numbers != expected_numbers:
                identity_issues.append(
                    f"native pin inventory is {', '.join(sorted(actual_numbers or ())) or 'unknown'}; "
                    f"expected {', '.join(sorted(expected_numbers))}"
                )
            identity_issues.extend(
                rating_inventory_issues(observed, requirement.reference, expected_numbers)
            )

        identity_ok = not identity_issues
        checks.append(
            ElectricalCheck(
                id=f"{base}/identity",
                status="PASS" if identity_ok else "FAIL",
                detail=(
                    f"{requirement.reference} matches the reviewed symbol, footprint, PART_ID, "
                    "population, and complete native pin inventory."
                    if identity_ok
                    else f"{requirement.reference}: {'; '.join(identity_issues)}."
                ),
            )
        )

        valid_contacts: set[str] = set()
        for contact in requirement.contacts:
            pin = f"{requirement.reference}.{contact.pin_number}"
            pin_key = pin.casefold()
            assignment_issues: list[str] = []
            if pin_key not in known_pins:
                assignment_issues.append(f"{pin} is absent from the native pin inventory")
            actual_function = pin_functions.get(pin_key)
            if actual_function != contact.expected_function.casefold():
                assignment_issues.append(
                    f"pin function is {actual_function or 'unknown'}; "
                    f"expected {contact.expected_function}"
                )
            if contact.expected_electrical_type is not None:
                assignment_issues.extend(
                    pin_electrical_type_issues(observed, {pin: contact.expected_electrical_type})
                )
            actual_nets = pin_nets.get(pin_key, ())
            if reliable.get(native_pin_key(pin)) != contact.expected_net:
                assignment_issues.append(
                    f"{pin} native connectivity evidence is incomplete or inconsistent"
                )
            if pin_key in open_pins:
                assignment_issues.append(f"{pin} is explicitly unconnected in native evidence")
            if actual_nets != (contact.expected_net,):
                assigned = ", ".join(sorted(actual_nets)) if actual_nets else "unconnected"
                assignment_issues.append(
                    f"net assignment is {assigned}; expected {contact.expected_net}"
                )

            assignment_ok = not assignment_issues
            if identity_ok and assignment_ok:
                valid_contacts.add(contact.id.casefold())
            checks.append(
                ElectricalCheck(
                    id=f"{base}/contact-{contact.id}/assignment",
                    status="PASS" if assignment_ok else "FAIL",
                    detail=(
                        f"{pin} has the reviewed {contact.expected_function} function on "
                        f"{contact.expected_net}."
                        if assignment_ok
                        else f"{pin}: {'; '.join(assignment_issues)}."
                    ),
                )
            )

            if contact.voltage_limit is not None:
                reference_pin = (
                    f"{requirement.reference}.{contact.voltage_limit.reference_pin_number}"
                )
                reference_nets = pin_nets.get(reference_pin.casefold(), ())
                reference_function = contact.voltage_limit.expected_reference_function
                reference_issues: list[str] = []
                reference_pin_key = reference_pin.casefold()
                if (
                    reliable.get(native_pin_key(reference_pin))
                    != contact.voltage_limit.expected_reference_net
                ):
                    reference_issues.append(
                        f"{reference_pin} native connectivity evidence is incomplete or inconsistent"
                    )
                if not identity_ok or not assignment_ok:
                    reference_issues.append("contact identity or assignment failed")
                if reference_pin_key not in known_pins or reference_pin_key in open_pins:
                    reference_issues.append(f"{reference_pin} is missing or explicitly open")
                actual_function = pin_functions.get(reference_pin_key)
                reference_type = contact.voltage_limit.expected_reference_electrical_type
                if reference_type is not None:
                    reference_issues.extend(
                        pin_electrical_type_issues(observed, {reference_pin: reference_type})
                    )
                if (
                    reference_function is not None
                    and actual_function != reference_function.casefold()
                ):
                    reference_issues.append(
                        f"{reference_pin} function is {actual_function or 'unknown'}; "
                        f"expected {reference_function}"
                    )
                if reference_nets != (contact.voltage_limit.expected_reference_net,):
                    reference_issues.append(
                        f"{reference_pin} net is {', '.join(reference_nets) or 'unconnected'}; "
                        f"expected {contact.voltage_limit.expected_reference_net}"
                    )
                if contact.expected_net in reference_nets:
                    reference_issues.append("contact and reference share the same net")
                checks.append(
                    connector_contact_voltage_check(
                        contact.voltage_limit,
                        f"{base}/contact-{contact.id}/voltage",
                        pin + " to " + reference_pin,
                        assignment_issues=tuple(reference_issues),
                    )
                )

            if contact.loss_limit is not None:
                loss_id = f"{base}/contact-{contact.id}/resistive-loss"
                if identity_ok and assignment_ok:
                    checks.append(
                        connector_contact_loss_check(
                            contact.loss_limit, contact.maximum_expected_current_a, loss_id, pin
                        )
                    )
                else:
                    checks.append(
                        ElectricalCheck(
                            id=loss_id,
                            status="NOT_APPLICABLE",
                            detail="Contact loss requires verified native contact identity and assignment.",
                        )
                    )
            if contact.pulse_limit is not None:
                checks.extend(
                    connector_contact_pulse_checks(
                        contact.pulse_limit,
                        f"{base}/contact-{contact.id}/pulse",
                        pin,
                        applicable=identity_ok and assignment_ok,
                    )
                )
            if contact.pulse_loss_limit is not None and contact.pulse_limit is not None:
                checks.extend(
                    connector_pulse_loss_checks(
                        contact.pulse_loss_limit,
                        contact.pulse_limit.maximum_pulse_current_a,
                        contact.pulse_limit.maximum_pulse_duration_s,
                        f"{base}/contact-{contact.id}/pulse-loss",
                        pin,
                        applicable=identity_ok
                        and assignment_ok
                        and contact.pulse_limit.maximum_pulse_duration_s
                        <= contact.pulse_limit.rated_pulse_duration_s,
                    )
                )
            if contact.repetition_limit is not None and contact.pulse_limit is not None:
                checks.extend(
                    connector_contact_repetition_checks(
                        contact.pulse_limit,
                        contact.repetition_limit,
                        f"{base}/contact-{contact.id}/repetition",
                        pin,
                        applicable=identity_ok and assignment_ok,
                    )
                )
            if contact.thermal_limit is not None and contact.loss_limit is not None:
                ambient = connector_thermal_ambient_coverage(
                    contact.thermal_limit,
                    requirement.loaded_contact_populations,
                    contact.id,
                    f"{base}/contact-{contact.id}/thermal-ambient-coverage",
                )
                if ambient is not None:
                    checks.append(ambient)
                checks.append(
                    connector_contact_thermal_check(
                        contact.loss_limit,
                        contact.thermal_limit,
                        contact.maximum_expected_current_a,
                        f"{base}/contact-{contact.id}/temperature",
                        pin,
                        applicable=identity_ok and assignment_ok,
                        pulse=contact.pulse_limit,
                        repetition=contact.repetition_limit,
                    )
                )
            if contact.fuse_withstand is not None:
                withstand = connector_fuse_withstand_check(
                    contact.fuse_withstand,
                    contact.expected_net,
                    fuse_requirements,
                    observed,
                    f"{base}/contact-{contact.id}/fuse-withstand",
                    applicable=identity_ok and assignment_ok,
                )
                checks.append(withstand)
                duration = connector_fuse_duration_check(
                    contact.fuse_withstand,
                    fuse_requirements,
                    observed,
                    f"{base}/contact-{contact.id}/fuse-duration",
                    withstand_verified=withstand.status == "PASS",
                )
                if duration is not None:
                    checks.append(duration)
                peak = connector_fuse_peak_check(
                    contact.fuse_withstand,
                    fuse_requirements,
                    f"{base}/contact-{contact.id}/fuse-peak",
                    withstand_verified=withstand.status == "PASS",
                )
                if peak is not None:
                    checks.append(peak)
            initial = connector_initial_temperature_check(
                contact,
                f"{base}/contact-{contact.id}/thermal",
                applicable=identity_ok and assignment_ok,
            )
            if initial is not None:
                checks.append(initial)
            if contact.pulse_thermal_budget is not None:
                assert contact.loss_limit is not None and contact.pulse_limit is not None
                if contact.periodic_thermal_budget is not None:
                    assert contact.repetition_limit is not None
                    checks.extend(
                        connector_periodic_thermal_checks(
                            contact.loss_limit,
                            contact.pulse_limit,
                            contact.repetition_limit,
                            contact.pulse_thermal_budget,
                            contact.periodic_thermal_budget,
                            f"{base}/contact-{contact.id}/periodic-thermal",
                            applicable=identity_ok
                            and assignment_ok
                            and (initial is None or initial.status == "PASS"),
                        )
                    )
                else:
                    checks.extend(
                        connector_pulse_thermal_checks(
                            contact.loss_limit,
                            contact.pulse_limit,
                            contact.pulse_thermal_budget,
                            f"{base}/contact-{contact.id}/pulse-thermal",
                            applicable=identity_ok
                            and assignment_ok
                            and (initial is None or initial.status == "PASS"),
                            repeated=contact.repetition_limit is not None,
                        )
                    )
            if contact.current_derating is not None:
                linked = connector_derating_thermal_link(
                    contact,
                    f"{base}/contact-{contact.id}/current-derating",
                    applicable=identity_ok and assignment_ok,
                )
                if linked is not None:
                    checks.append(linked)
                checks.extend(
                    connector_current_derating_checks(
                        contact.current_derating,
                        contact.maximum_expected_current_a,
                        contact.rated_current_a,
                        contact.derated_allowable_current_a,
                        contact.maximum_utilization_fraction,
                        f"{base}/contact-{contact.id}/current-derating",
                        applicable=identity_ok and assignment_ok,
                    )
                )
            current_id = f"{base}/contact-{contact.id}/utilization"
            if identity_ok and assignment_ok:
                utilization, passed = rating_utilization(
                    contact.maximum_expected_current_a,
                    contact.derated_allowable_current_a,
                    contact.maximum_utilization_fraction,
                )
                checks.append(
                    ElectricalCheck(
                        id=current_id,
                        status="PASS" if passed else "FAIL",
                        detail=(
                            f"{contact.maximum_expected_current_a:g} A maximum expected current on "
                            f"{pin} uses {utilization_text(utilization)} of the "
                            f"{contact.derated_allowable_current_a:g} A reviewed allowable "
                            f"contact current; project limit is "
                            f"{contact.maximum_utilization_fraction:.6g}. Source rating: "
                            f"{contact.rated_current_a:g} A from {contact.rating_source} "
                            f"({contact.rating_conditions}). Derating basis: "
                            f"{contact.derating_basis}. Load basis: {contact.load_basis}."
                        ),
                        observed=utilization,
                        unit="fraction",
                    )
                )
            else:
                checks.append(
                    ElectricalCheck(
                        id=current_id,
                        status="NOT_APPLICABLE",
                        detail=(
                            "Contact current was not compared because the exact native connector "
                            "identity or pin/function/net assignment does not match the reviewed "
                            "requirement."
                        ),
                    )
                )
        by_id = {contact.id.casefold(): contact for contact in requirement.contacts}
        for loop in requirement.loop_loss_limits:
            supply = by_id[loop.supply_contact_id.casefold()]
            return_contact = by_id[loop.return_contact_id.casefold()]
            assert supply.loss_limit is not None and return_contact.loss_limit is not None
            checks.extend(
                connector_loop_loss_checks(
                    loop,
                    supply.loss_limit.maximum_resistance_ohms,
                    return_contact.loss_limit.maximum_resistance_ohms,
                    f"{base}/loop/{loop.supply_contact_id}/{loop.return_contact_id}",
                    applicable=identity_ok
                    and all(
                        id_.casefold() in valid_contacts
                        for id_ in (loop.supply_contact_id, loop.return_contact_id)
                    ),
                )
            )
        checks.extend(contact_group_checks(requirement, valid_contacts, base))
        checks.extend(loaded_contact_checks(requirement, valid_contacts, base))
    return tuple(checks)
