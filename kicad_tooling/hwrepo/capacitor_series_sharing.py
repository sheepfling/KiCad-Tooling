"""Bound individual capacitor voltage in an ideal series stack."""

from math import isfinite

from .capacitor_dc_balancing import (
    balancing_evidence_matches,
    balancing_power_checks,
    balancing_voltage_checks,
    dc_balancing_checks,
)
from .capacitor_discharge import discharge_reverse_checks
from .capacitor_initial_voltage import initial_voltage_checks
from .capacitor_leakage_screen import (
    leakage_adjusted_power_checks,
    leakage_adjusted_resistor_voltage_checks,
    leakage_adjusted_voltage_checks,
    leakage_screen_check,
)
from .capacitor_series_fault import single_short_resistor_checks, single_short_voltage_checks
from .capacitor_series_nominal import series_nominal_checks
from .component_rating_models import ComponentVoltageRatingAnalysis
from .electrical_report_models import ElectricalCheck
from .native_pin_evidence import exact_native_pin_assignments
from .native_pin_identity import is_native_pin_reference, native_pin_key
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import native_open_pins, netlist_pin_net_assignments
from .rating_utilization import exact_measure


def series_sharing_checks(
    spec: ComponentVoltageRatingAnalysis, verified: set[str], observed: NetlistContract
) -> tuple[ElectricalCheck, ...]:
    """Use worst-case inverse capacitance ratios for each series member."""
    by_id = {item.id.casefold(): item for item in spec.requirements}
    exact_assignments = exact_native_pin_assignments(observed)
    pin_assignments = netlist_pin_net_assignments(observed)
    open_pins = native_open_pins(observed)
    checks: list[ElectricalCheck] = []
    for group in spec.series_sharing:
        unbranched = True
        for left, right in zip(group.members, group.members[1:], strict=False):
            first = by_id[left.requirement_id.casefold()]
            second = by_id[right.requirement_id.casefold()]
            midpoint_pins = observed.nets.get(first.nets[1], ())
            actual = {native_pin_key(pin) for pin in midpoint_pins if is_native_pin_reference(pin)}
            expected = {native_pin_key(first.pins[1]), native_pin_key(second.pins[0])}
            if group.dc_balancing:
                for member in group.dc_balancing:
                    expected.update(
                        native_pin_key(pin)
                        for pin, net in zip(member.pins, member.nets, strict=True)
                        if net == first.nets[1]
                    )
            unbranched = (
                unbranched
                and all(is_native_pin_reference(pin) for pin in midpoint_pins)
                and actual == expected
                and len(midpoint_pins) == len(actual)
                and all(
                    pin.casefold() not in open_pins
                    and pin_assignments.get(pin.casefold()) == (first.nets[1],)
                    and is_native_pin_reference(pin)
                    and exact_assignments.get(native_pin_key(pin)) == first.nets[1]
                    for pin in midpoint_pins
                )
            )
        members_verified = all(item.requirement_id.casefold() in verified for item in group.members)
        nominal_checks = series_nominal_checks(
            group, by_id, observed, unbranched and members_verified
        )
        checks.extend(nominal_checks)
        members_verified = members_verified and all(
            check.status == "PASS" for check in nominal_checks
        )
        if group.dc_balancing:
            members_verified = members_verified and balancing_evidence_matches(group, observed)
        checks.extend(single_short_voltage_checks(group, by_id, unbranched and members_verified))
        checks.extend(single_short_resistor_checks(group, unbranched and members_verified))
        checks.extend(initial_voltage_checks(group, by_id, unbranched and members_verified))
        checks.extend(discharge_reverse_checks(group, by_id, unbranched and members_verified))
        checks.append(
            ElectricalCheck(
                id=f"capacitor-series/{group.id}/topology",
                status="PASS" if unbranched and members_verified else "FAIL",
                detail=(
                    "All reviewed capacitors form an unbranched native series chain."
                    if unbranched and members_verified
                    else "A native member differs or an intermediate net contains other connections."
                ),
            )
        )
        screen = leakage_screen_check(group)
        if screen is not None:
            checks.append(screen)
        dc_applicable = (
            unbranched and members_verified and (screen is None or screen.status == "PASS")
        )
        checks.extend(dc_balancing_checks(group, by_id, dc_applicable))
        checks.extend(balancing_power_checks(group, dc_applicable))
        checks.extend(balancing_voltage_checks(group, dc_applicable))
        checks.extend(leakage_adjusted_voltage_checks(group, by_id, dc_applicable))
        checks.extend(leakage_adjusted_power_checks(group, dc_applicable))
        checks.extend(leakage_adjusted_resistor_voltage_checks(group, dc_applicable))
        for member in group.members:
            check_id = f"capacitor-series/{group.id}/{member.requirement_id}/voltage"
            if not unbranched or not members_verified:
                checks.append(
                    ElectricalCheck(
                        id=check_id,
                        status="NOT_APPLICABLE",
                        detail="Series sharing requires matching native members and unbranched intermediate nets.",
                    )
                )
                checks.append(
                    ElectricalCheck(
                        id=f"capacitor-series/{group.id}/{member.requirement_id}/declared-stress",
                        status="NOT_APPLICABLE",
                        detail="Series sharing requires matching native members and unbranched intermediate nets.",
                    )
                )
                continue
            inverse = 1 / exact_measure(member.minimum_capacitance_f)
            others = sum(
                1 / exact_measure(item.maximum_capacitance_f)
                for item in group.members
                if item.requirement_id.casefold() != member.requirement_id.casefold()
            )
            stress = exact_measure(group.maximum_stack_voltage_v) * inverse / (inverse + others)
            rating = by_id[member.requirement_id.casefold()]
            allowance = exact_measure(
                rating.derated_allowable_voltage_v or rating.rated_working_voltage_v
            ) * exact_measure(rating.maximum_utilization_fraction)
            try:
                display = float(stress)
            except OverflowError:
                display = float("inf")
            checks.append(
                ElectricalCheck(
                    id=check_id,
                    status="PASS" if stress <= allowance else "FAIL",
                    detail=(
                        f"Ideal capacitive sharing bounds {rating.reference} at {display:.6g} V "
                        f"against its reviewed voltage limit. Member basis: {member.basis}. Stack basis: {group.basis}."
                    ),
                    observed=display if isfinite(display) else None,
                    unit="V",
                )
            )
            checks.append(
                ElectricalCheck(
                    id=f"capacitor-series/{group.id}/{member.requirement_id}/declared-stress",
                    status="PASS"
                    if stress <= exact_measure(rating.maximum_expected_voltage_v)
                    else "FAIL",
                    detail=(
                        f"Ideal series bound {stress} V must fit {rating.reference}'s declared "
                        f"forward stress {rating.maximum_expected_voltage_v:g} V."
                    ),
                    observed=display if isfinite(display) else None,
                    unit="V",
                )
            )
    return tuple(checks)
