"""Extract reviewed connector contact and voltage-reference net assignments."""

from .authored_pin_net_assignment import AuthoredPinNetAssignment
from .connector_contact_rating_models import ConnectorContactRatingAnalysis


def connector_authored_pin_net_assignments(
    analysis: ConnectorContactRatingAnalysis,
) -> tuple[AuthoredPinNetAssignment, ...]:
    """Return all explicitly rated connector pin assignments."""
    rows: list[AuthoredPinNetAssignment] = []
    for requirement in analysis.requirements:
        for contact in requirement.contacts:
            rows.append(
                AuthoredPinNetAssignment(
                    pin=f"{requirement.reference}.{contact.pin_number}",
                    net=contact.expected_net,
                    source=f"connector contact rating {requirement.id!r}/{contact.id!r}",
                )
            )
            if contact.voltage_limit is not None:
                limit = contact.voltage_limit
                rows.append(
                    AuthoredPinNetAssignment(
                        pin=f"{requirement.reference}.{limit.reference_pin_number}",
                        net=limit.expected_reference_net,
                        source=f"connector voltage reference {requirement.id!r}/{contact.id!r}",
                    )
                )
    return tuple(rows)
