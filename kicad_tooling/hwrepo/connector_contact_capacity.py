"""Permitted current for a verified contact, including reviewed derating."""

from fractions import Fraction

from .connector_contact_rating_models import ConnectorContactCurrentRequirement
from .connector_current_derating import contact_derated_current
from .connector_derating_thermal_link import connector_derating_thermal_link
from .rating_utilization import exact_measure


def permitted_contact_current(contact: ConnectorContactCurrentRequirement) -> Fraction:
    """Return a conservative bound for group screening of an already verified contact."""
    allowance = exact_measure(contact.derated_allowable_current_a)
    curve = contact.current_derating
    if curve is not None:
        linked = connector_derating_thermal_link(contact, "capacity", applicable=True)
        current = contact_derated_current(curve)
        if current is None or (linked is not None and linked.status != "PASS"):
            return Fraction(0)
        if any(
            exact_measure(point.allowable_current_a) > exact_measure(contact.rated_current_a)
            for point in curve.points
        ):
            return Fraction(0)
        allowance = min(allowance, current)
    return min(
        exact_measure(contact.maximum_expected_current_a),
        allowance * exact_measure(contact.maximum_utilization_fraction),
    )
