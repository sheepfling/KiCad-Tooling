"""Compare authored sums of contact current bounds with connector limits."""

from decimal import Decimal
from fractions import Fraction

from .connector_contact_rating_models import ConnectorContactRatingRequirement
from .connector_current_allocations import contact_allocation_check
from .connector_multiple_open_capacity import multiple_open_capacity_check
from .connector_multiple_open_checks import multiple_open_checks
from .connector_multiple_open_coverage import multiple_open_coverage
from .connector_open_contact_checks import open_contact_checks
from .connector_parallel_current import (
    parallel_bank_current_check,
    parallel_contact_current_check,
)
from .connector_scenario_population import scenario_population_checks
from .connector_scenario_thermal import scenario_thermal_checks
from .connector_single_open_capacity import single_open_capacity_check
from .electrical_report_models import ElectricalCheck
from .rating_utilization import fractional_rating_utilization, utilization_text


def contact_group_checks(
    requirement: ConnectorContactRatingRequirement, valid_contacts: set[str], base: str
) -> tuple[ElectricalCheck, ...]:
    contacts = {contact.id.casefold(): contact for contact in requirement.contacts}
    checks: list[ElectricalCheck] = []
    for group in requirement.current_groups:
        check_id = f"{base}/group-{group.id}/utilization"
        members = tuple(contacts[ref.casefold()] for ref in group.contact_ids)
        coverage = multiple_open_coverage(group, f"{base}/group-{group.id}")
        if coverage is not None:
            checks.append(coverage)
        assignments_valid = all(ref.casefold() in valid_contacts for ref in group.contact_ids)
        checks.extend(
            open_contact_checks(group, members, assignments_valid, f"{base}/group-{group.id}")
        )
        if not assignments_valid:
            checks.extend(multiple_open_checks(group, members, False, f"{base}/group-{group.id}"))
            checks.append(
                ElectricalCheck(
                    id=check_id,
                    status="NOT_APPLICABLE",
                    detail="Group current was not compared because a contact assignment differs.",
                )
            )
            if group.required_parallel_current_a is not None:
                checks.append(
                    ElectricalCheck(
                        id=f"{base}/group-{group.id}/parallel-demand",
                        status="NOT_APPLICABLE",
                        detail="Parallel demand was not compared because a contact assignment differs.",
                    )
                )
                checks.append(
                    ElectricalCheck(
                        id=f"{base}/group-{group.id}/parallel-bank-demand",
                        status="NOT_APPLICABLE",
                        detail="Parallel bank demand requires valid contact assignments.",
                    )
                )
            if group.parallel_allocation is not None:
                checks.append(
                    ElectricalCheck(
                        id=f"{base}/group-{group.id}/parallel-allocation",
                        status="NOT_APPLICABLE",
                        detail="Allocation was not compared because a contact assignment differs.",
                    )
                )
            if group.require_single_open_capacity:
                checks.append(
                    ElectricalCheck(
                        id=f"{base}/group-{group.id}/single-open-capacity",
                        status="NOT_APPLICABLE",
                        detail="Single-open capacity requires valid contact assignments.",
                    )
                )
            if group.open_contact_capacity_loss_count is not None:
                checks.append(
                    ElectricalCheck(
                        id=f"{base}/group-{group.id}/multiple-open-capacity",
                        status="NOT_APPLICABLE",
                        detail="Multiple-open capacity requires valid contact assignments.",
                    )
                )
            continue
        total = sum(
            (
                Fraction(Decimal(str(contacts[ref.casefold()].maximum_expected_current_a)))
                for ref in group.contact_ids
            ),
            Fraction(0),
        )
        utilization, passed = fractional_rating_utilization(
            total, group.allowable_total_current_a, group.maximum_utilization_fraction
        )
        checks.append(
            ElectricalCheck(
                id=check_id,
                status="PASS" if passed else "FAIL",
                detail=(
                    f"Contacts {', '.join(group.contact_ids)} use {utilization_text(utilization)} "
                    f"of the {group.allowable_total_current_a:g} A reviewed total allowance; "
                    f"limit {group.maximum_utilization_fraction:g}. "
                    f"Source rating: {group.rated_total_current_a:g} A from {group.rating_source} "
                    f"({group.rating_conditions}). Derating basis: {group.derating_basis}. "
                    f"Load basis: {group.load_basis}."
                ),
                observed=utilization,
                unit="fraction",
            )
        )
        if group.required_parallel_current_a is not None:
            checks.append(
                parallel_contact_current_check(
                    group,
                    tuple(contacts[ref.casefold()] for ref in group.contact_ids),
                    f"{base}/group-{group.id}/parallel-demand",
                )
            )
            checks.append(
                parallel_bank_current_check(group, f"{base}/group-{group.id}/parallel-bank-demand")
            )
        if group.parallel_allocation is not None:
            checks.extend(
                scenario_population_checks(
                    requirement,
                    group.parallel_allocation,
                    set(),
                    valid_contacts,
                    f"{base}/group-{group.id}/parallel-allocation",
                )
            )
            checks.extend(
                scenario_thermal_checks(
                    group.parallel_allocation,
                    members,
                    f"{base}/group-{group.id}/parallel-allocation",
                )
            )
            checks.append(
                contact_allocation_check(
                    group,
                    tuple(contacts[ref.casefold()] for ref in group.contact_ids),
                    f"{base}/group-{group.id}/parallel-allocation",
                )
            )
        if group.require_single_open_capacity:
            checks.append(
                single_open_capacity_check(
                    group,
                    members,
                    f"{base}/group-{group.id}/single-open-capacity",
                )
            )
        for scenario in group.open_contact_scenarios:
            checks.extend(
                scenario_population_checks(
                    requirement,
                    scenario.allocation,
                    {scenario.open_contact_id},
                    valid_contacts,
                    f"{base}/group-{group.id}/open-{scenario.open_contact_id}",
                )
            )
        for multiple in group.multiple_open_scenarios:
            names = "+".join(sorted(multiple.open_contact_ids, key=str.casefold))
            checks.extend(
                scenario_population_checks(
                    requirement,
                    multiple.allocation,
                    set(multiple.open_contact_ids),
                    valid_contacts,
                    f"{base}/group-{group.id}/multiple-open-{names}",
                )
            )
        if group.open_contact_capacity_loss_count is not None:
            checks.append(
                multiple_open_capacity_check(
                    group, members, f"{base}/group-{group.id}/multiple-open-capacity"
                )
            )
        checks.extend(multiple_open_checks(group, members, True, f"{base}/group-{group.id}"))
    return tuple(checks)
