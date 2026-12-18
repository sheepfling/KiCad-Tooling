"""Screen necessary contact capacity after a reviewed number of losses."""

from decimal import Decimal

from .connector_contact_rating_models import (
    ConnectorContactCurrentRequirement,
    ConnectorContactGroupCurrentLimit,
)
from .connector_single_open_capacity import worst_open_capacity
from .electrical_report_models import ElectricalCheck
from .rating_utilization import exact_measure


def multiple_open_capacity_check(
    group: ConnectorContactGroupCurrentLimit,
    contacts: tuple[ConnectorContactCurrentRequirement, ...],
    check_id: str,
) -> ElectricalCheck:
    """Check unchanged demand after the worst permitted combination of losses."""
    count = group.open_contact_capacity_loss_count
    demand = group.required_parallel_current_a
    if count is None or demand is None:
        raise ValueError("Multiple-open capacity requires a loss count and parallel demand")
    surviving, lost = worst_open_capacity(contacts, count)
    display = Decimal(surviving.numerator) / Decimal(surviving.denominator)
    return ElectricalCheck(
        id=check_id,
        status="PASS" if surviving >= exact_measure(demand) else "FAIL",
        detail=(
            f"Worst permitted capacity after {count} contact losses is {display:.6g} A "
            f"with {', '.join(lost)} open, for {demand:g} A required. "
            f"Basis: {group.parallel_current_basis}. This necessary bound does not "
            "establish current sharing or a fault-state operating point."
        ),
    )
