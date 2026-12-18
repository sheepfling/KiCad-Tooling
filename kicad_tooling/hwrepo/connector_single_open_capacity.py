"""Screen necessary parallel capacity after loss of any one contact."""

from decimal import Decimal

from .connector_contact_rating_models import (
    ConnectorContactCurrentRequirement,
    ConnectorContactGroupCurrentLimit,
)
from .connector_parallel_current import permitted_contact_capacity
from .electrical_report_models import ElectricalCheck
from .rating_utilization import exact_measure


def single_open_capacity_check(
    group: ConnectorContactGroupCurrentLimit,
    contacts: tuple[ConnectorContactCurrentRequirement, ...],
    check_id: str,
) -> ElectricalCheck:
    """Check the unchanged demand under the worst single-contact loss."""
    if group.required_parallel_current_a is None or len(contacts) < 2:
        raise ValueError("Single-open capacity requires parallel demand and at least two contacts")
    bounds = [(contact.id, permitted_contact_capacity((contact,))) for contact in contacts]
    total = sum((bound for _, bound in bounds), start=exact_measure(0))
    largest = max(bound for _, bound in bounds)
    surviving = total - largest
    limiting = ", ".join(
        sorted((name for name, bound in bounds if bound == largest), key=str.casefold)
    )
    display = Decimal(surviving.numerator) / Decimal(surviving.denominator)
    return ElectricalCheck(
        id=check_id,
        status="PASS" if surviving >= exact_measure(group.required_parallel_current_a) else "FAIL",
        detail=(
            f"Worst single-open permitted contact capacity is {display:.6g} A with "
            f"{limiting} open, for {group.required_parallel_current_a:g} A required. "
            f"Basis: {group.parallel_current_basis}. This necessary bound does not establish "
            "current sharing or a fault-state operating point."
        ),
    )
