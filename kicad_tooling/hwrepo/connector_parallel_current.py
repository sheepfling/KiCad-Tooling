"""Check the necessary current envelope for an authored parallel contact group."""

from decimal import Decimal
from fractions import Fraction

from .connector_contact_rating_models import (
    ConnectorContactCurrentRequirement,
    ConnectorContactGroupCurrentLimit,
)
from .electrical_report_models import ElectricalCheck


def parallel_contact_current_check(
    group: ConnectorContactGroupCurrentLimit,
    contacts: tuple[ConnectorContactCurrentRequirement, ...],
    check_id: str,
) -> ElectricalCheck:
    """Compare demand with the sum of permitted per-contact upper bounds."""
    if group.required_parallel_current_a is None:
        raise ValueError("A parallel contact check requires an authored current demand")

    def exact(value: float) -> Fraction:
        return Fraction(Decimal(str(value)))

    capacity = sum(
        (
            min(
                exact(contact.maximum_expected_current_a),
                exact(contact.derated_allowable_current_a)
                * exact(contact.maximum_utilization_fraction),
            )
            for contact in contacts
        ),
        Fraction(0),
    )
    demand = exact(group.required_parallel_current_a)
    display_capacity = Decimal(capacity.numerator) / Decimal(capacity.denominator)
    return ElectricalCheck(
        id=check_id,
        status="PASS" if capacity >= demand else "FAIL",
        detail=(
            f"Parallel contacts {', '.join(group.contact_ids)} have a combined permitted "
            f"current bound of {display_capacity:.6g} A for {group.required_parallel_current_a:g} A "
            f"required load. Basis: {group.parallel_current_basis}. "
            "This necessary envelope does not establish current sharing."
        ),
    )
