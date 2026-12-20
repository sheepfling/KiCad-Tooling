"""Evaluate reviewed allocations for simultaneous open-contact scenarios."""

from .connector_contact_rating_models import (
    ConnectorContactCurrentRequirement,
    ConnectorContactGroupCurrentLimit,
)
from .connector_current_allocations import allocation_check
from .connector_scenario_thermal import scenario_thermal_checks
from .electrical_report_models import ElectricalCheck
from .rating_utilization import rating_utilization, utilization_text


def multiple_open_checks(
    group: ConnectorContactGroupCurrentLimit,
    contacts: tuple[ConnectorContactCurrentRequirement, ...],
    assignments_valid: bool,
    base: str,
) -> tuple[ElectricalCheck, ...]:
    """Check each explicitly reviewed loss set without inferring sharing."""
    checks: list[ElectricalCheck] = []
    for scenario in sorted(
        group.multiple_open_scenarios,
        key=lambda item: tuple(sorted(name.casefold() for name in item.open_contact_ids)),
    ):
        lost = {name.casefold() for name in scenario.open_contact_ids}
        names = tuple(sorted(scenario.open_contact_ids, key=str.casefold))
        check_id = f"{base}/multiple-open-{'+'.join(names)}"
        if not assignments_valid:
            for suffix in ("", "/group-utilization"):
                checks.append(
                    ElectricalCheck(
                        id=check_id + suffix,
                        status="NOT_APPLICABLE",
                        detail="Multiple-open comparison requires valid contact assignments.",
                    )
                )
            continue
        survivors = tuple(contact for contact in contacts if contact.id.casefold() not in lost)
        allocation = allocation_check(
            scenario.allocation, scenario.required_current_a, survivors, check_id, fault_state=True
        )
        checks.extend(scenario_thermal_checks(scenario.allocation, survivors, check_id))
        detail = (
            f"With {', '.join(names)} open. {allocation.detail} Scenario basis: {scenario.basis}."
        )
        if scenario.load_shedding_basis is not None:
            detail += f" Load-shedding basis: {scenario.load_shedding_basis}."
        checks.append(allocation.model_copy(update={"detail": detail}))
        utilization, passed = rating_utilization(
            scenario.required_current_a,
            group.allowable_total_current_a,
            group.maximum_utilization_fraction,
        )
        checks.append(
            ElectricalCheck(
                id=f"{check_id}/group-utilization",
                status="PASS" if passed else "FAIL",
                detail=(
                    f"Multiple-open demand uses {utilization_text(utilization)} of the reviewed "
                    f"group allowance; limit {group.maximum_utilization_fraction:g}. "
                    f"Scenario basis: {scenario.basis}."
                ),
                observed=utilization,
                unit="fraction",
            )
        )
    return tuple(checks)
