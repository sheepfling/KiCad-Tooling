"""Evaluate heating at reviewed contact allocations after contact loss."""

from .connector_contact_loss import connector_contact_loss_check
from .connector_contact_rating_models import ConnectorContactCurrentRequirement
from .connector_contact_thermal import connector_contact_thermal_check
from .connector_current_allocation_models import ConnectorCurrentAllocation
from .connector_derating_thermal_link import connector_derating_thermal_link
from .electrical_report_models import ElectricalCheck


def scenario_thermal_checks(
    allocation: ConnectorCurrentAllocation,
    contacts: tuple[ConnectorContactCurrentRequirement, ...],
    base: str,
) -> tuple[ElectricalCheck, ...]:
    """Use each scenario's current for DC heating and linked derating evidence."""
    by_id = {contact.id.casefold(): contact for contact in contacts}
    checks: list[ElectricalCheck] = []
    for item in sorted(allocation.contacts, key=lambda entry: entry.contact_id.casefold()):
        contact = by_id[item.contact_id.casefold()]
        prefix = f"{base}/contact-{contact.id}"
        if contact.loss_limit is not None:
            checks.append(
                connector_contact_loss_check(
                    contact.loss_limit,
                    item.current_a,
                    f"{prefix}/resistive-loss",
                    contact.pin_number,
                )
            )
        if contact.thermal_limit is None or contact.loss_limit is None:
            continue
        if contact.pulse_limit is not None:
            checks.append(
                ElectricalCheck(
                    id=f"{prefix}/temperature",
                    status="NOT_APPLICABLE",
                    detail="A fault-state pulse envelope is required for contact heating.",
                )
            )
            continue
        scenario_contact = contact.model_copy(update={"maximum_expected_current_a": item.current_a})
        checks.append(
            connector_contact_thermal_check(
                contact.loss_limit,
                contact.thermal_limit,
                item.current_a,
                f"{prefix}/temperature",
                contact.pin_number,
                applicable=True,
            )
        )
        linked = connector_derating_thermal_link(
            scenario_contact, f"{prefix}/current-derating", applicable=True
        )
        if linked is not None:
            checks.append(linked)
    return tuple(checks)
