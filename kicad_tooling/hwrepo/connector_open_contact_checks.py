"""Check project-authored allocations after a specified contact opens."""

from .connector_contact_rating_models import (
    ConnectorContactCurrentRequirement,
    ConnectorContactGroupCurrentLimit,
)
from .connector_current_allocations import allocation_check
from .connector_scenario_thermal import scenario_thermal_checks
from .electrical_report_models import ElectricalCheck
from .rating_utilization import rating_utilization, utilization_text


def open_contact_checks(
    group: ConnectorContactGroupCurrentLimit,
    contacts: tuple[ConnectorContactCurrentRequirement, ...],
    assignments_valid: bool,
    base: str,
) -> tuple[ElectricalCheck, ...]:
    """Evaluate only reviewed scenarios; no failure tolerance is inferred."""
    checks: list[ElectricalCheck] = []
    if group.require_all_single_open_scenarios:
        covered = {scenario.open_contact_id.casefold() for scenario in group.open_contact_scenarios}
        missing = sorted(contact.id for contact in contacts if contact.id.casefold() not in covered)
        checks.append(
            ElectricalCheck(
                id=f"{base}/single-open-coverage",
                status="FAIL" if missing else "PASS",
                detail=(
                    f"Missing reviewed single-open scenarios for {', '.join(missing)}."
                    if missing
                    else "Every group contact has a reviewed single-open scenario."
                ),
            )
        )
    for scenario in sorted(
        group.open_contact_scenarios, key=lambda item: item.open_contact_id.casefold()
    ):
        check_id = f"{base}/open-{scenario.open_contact_id}"
        if not assignments_valid:
            checks.append(
                ElectricalCheck(
                    id=check_id,
                    status="NOT_APPLICABLE",
                    detail="Open-contact scenario was not compared because a contact assignment differs.",
                )
            )
            checks.append(
                ElectricalCheck(
                    id=f"{check_id}/group-utilization",
                    status="NOT_APPLICABLE",
                    detail="Open-contact group utilization requires valid contact assignments.",
                )
            )
            continue
        survivors = tuple(
            contact
            for contact in contacts
            if contact.id.casefold() != scenario.open_contact_id.casefold()
        )
        result = allocation_check(
            scenario.allocation, scenario.required_current_a, survivors, check_id, fault_state=True
        )
        checks.extend(scenario_thermal_checks(scenario.allocation, survivors, check_id))
        checks.append(
            result.model_copy(
                update={
                    "detail": f"With {scenario.open_contact_id} open. {result.detail} Scenario basis: {scenario.basis}."
                    + (
                        f" Load-shedding basis: {scenario.load_shedding_basis}."
                        if scenario.load_shedding_basis
                        else ""
                    )
                }
            )
        )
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
                    f"Open-contact demand uses {utilization_text(utilization)} of the reviewed "
                    f"group allowance; limit {group.maximum_utilization_fraction:g}. "
                    f"Scenario basis: {scenario.basis}."
                ),
                observed=utilization,
                unit="fraction",
            )
        )
    return tuple(checks)
