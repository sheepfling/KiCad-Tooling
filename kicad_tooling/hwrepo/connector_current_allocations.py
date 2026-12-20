"""Verify reviewed simultaneous allocations against contact and demand limits."""

from fractions import Fraction

from .connector_contact_capacity import permitted_contact_current
from .connector_contact_rating_models import (
    ConnectorContactCurrentRequirement,
    ConnectorContactGroupCurrentLimit,
)
from .connector_current_allocation_models import ConnectorCurrentAllocation
from .electrical_report_models import ElectricalCheck
from .model_primitives import ElectricalPositive
from .rating_utilization import exact_measure


def contact_allocation_check(
    group: ConnectorContactGroupCurrentLimit,
    contacts: tuple[ConnectorContactCurrentRequirement, ...],
    check_id: str,
) -> ElectricalCheck:
    """Check an authored operating point without inferring equal current sharing."""
    allocation = group.parallel_allocation
    if allocation is None or group.required_parallel_current_a is None:
        raise ValueError("A contact allocation and demand are required")
    return allocation_check(allocation, group.required_parallel_current_a, contacts, check_id)


def allocation_check(
    allocation: ConnectorCurrentAllocation,
    demand: ElectricalPositive,
    contacts: tuple[ConnectorContactCurrentRequirement, ...],
    check_id: str,
    *,
    fault_state: bool = False,
) -> ElectricalCheck:
    """Compare a validated allocation with the demand and each contact bound."""
    by_id = {contact.id.casefold(): contact for contact in contacts}
    total = Fraction(0)
    issues: list[str] = []
    for item in sorted(allocation.contacts, key=lambda entry: entry.contact_id.casefold()):
        contact = by_id[item.contact_id.casefold()]
        current = exact_measure(item.current_a)
        total += current
        # The normal expected current is a load estimate, not a fault-state rating.
        capacity_contact = (
            contact.model_copy(update={"maximum_expected_current_a": item.current_a})
            if fault_state
            else contact
        )
        limit = permitted_contact_current(capacity_contact)
        if current > limit:
            issues.append(f"{contact.id} exceeds its permitted current bound")
    if total != exact_measure(demand):
        issues.append("allocated current does not equal the required parallel demand")
    outcome = "; ".join(issues) if issues else "all contact bounds and the demand match"
    return ElectricalCheck(
        id=check_id,
        status="FAIL" if issues else "PASS",
        detail=f"Reviewed simultaneous allocation: {outcome}. Basis: {allocation.basis}.",
    )
