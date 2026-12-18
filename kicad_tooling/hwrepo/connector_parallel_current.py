"""Check the necessary current envelope for an authored parallel contact group."""

from decimal import Decimal
from fractions import Fraction

from .connector_contact_rating_models import (
    ConnectorContactCurrentRequirement,
    ConnectorContactGroupCurrentLimit,
)
from .electrical_report_models import ElectricalCheck
from .rating_utilization import exact_measure, rating_utilization, utilization_text


def permitted_contact_capacity(
    contacts: tuple[ConnectorContactCurrentRequirement, ...],
) -> Fraction:
    """Sum contact bounds without assuming a current-sharing allocation."""
    return sum(
        (
            min(
                exact_measure(contact.maximum_expected_current_a),
                exact_measure(contact.derated_allowable_current_a)
                * exact_measure(contact.maximum_utilization_fraction),
            )
            for contact in contacts
        ),
        Fraction(0),
    )


def parallel_contact_current_check(
    group: ConnectorContactGroupCurrentLimit,
    contacts: tuple[ConnectorContactCurrentRequirement, ...],
    check_id: str,
) -> ElectricalCheck:
    """Compare demand with the sum of permitted per-contact upper bounds."""
    if group.required_parallel_current_a is None:
        raise ValueError("A parallel contact check requires an authored current demand")

    capacity = permitted_contact_capacity(contacts)
    demand = exact_measure(group.required_parallel_current_a)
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


def parallel_bank_current_check(
    group: ConnectorContactGroupCurrentLimit, check_id: str
) -> ElectricalCheck:
    """Compare simultaneous parallel demand with the reviewed bank limit."""
    if group.required_parallel_current_a is None:
        raise ValueError("A parallel bank check requires an authored current demand")
    utilization, passed = rating_utilization(
        group.required_parallel_current_a,
        group.allowable_total_current_a,
        group.maximum_utilization_fraction,
    )
    return ElectricalCheck(
        id=check_id,
        status="PASS" if passed else "FAIL",
        detail=(
            f"Parallel demand uses {utilization_text(utilization)} of the reviewed "
            f"{group.allowable_total_current_a:g} A bank allowance; "
            f"limit {group.maximum_utilization_fraction:g}. "
            f"Demand basis: {group.parallel_current_basis}. Rating: {group.rating_source}."
        ),
        observed=utilization,
        unit="fraction",
    )
