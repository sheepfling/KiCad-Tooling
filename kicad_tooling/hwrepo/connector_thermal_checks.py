"""Contact thermal and derating checks for a verified connector."""

from .connector_contact_rating_models import (
    ConnectorContactCurrentRequirement,
    ConnectorContactRatingRequirement,
)
from .connector_contact_repetition import connector_contact_repetition_checks
from .connector_contact_thermal import (
    connector_contact_thermal_check,
    connector_thermal_ambient_coverage,
)
from .connector_current_derating import connector_current_derating_checks
from .connector_derating_thermal_link import connector_derating_thermal_link
from .connector_periodic_thermal import connector_periodic_thermal_checks
from .connector_pulse_resistance import transient_contact_loss
from .connector_pulse_thermal import connector_pulse_thermal_checks
from .connector_thermal_initial import connector_initial_temperature_check
from .electrical_report_models import ElectricalCheck


def contact_thermal_checks(
    contact: ConnectorContactCurrentRequirement,
    requirement: ConnectorContactRatingRequirement,
    base: str,
    pin: str,
    *,
    applicable: bool,
) -> tuple[ElectricalCheck, ...]:
    """Evaluate optional contact repetition, thermal and derating budgets."""
    checks: list[ElectricalCheck] = []
    identity_ok, assignment_ok = applicable, applicable
    if contact.repetition_limit is not None and contact.pulse_limit is not None:
        checks.extend(
            connector_contact_repetition_checks(
                contact.pulse_limit,
                contact.repetition_limit,
                f"{base}/contact-{contact.id}/repetition",
                pin,
                applicable=identity_ok and assignment_ok,
            )
        )
    if contact.thermal_limit is not None and contact.loss_limit is not None:
        ambient = connector_thermal_ambient_coverage(
            contact.thermal_limit,
            requirement.loaded_contact_populations,
            contact.id,
            f"{base}/contact-{contact.id}/thermal-ambient-coverage",
        )
        if ambient is not None:
            checks.append(ambient)
        checks.append(
            connector_contact_thermal_check(
                contact.loss_limit,
                contact.thermal_limit,
                contact.maximum_expected_current_a,
                f"{base}/contact-{contact.id}/temperature",
                pin,
                applicable=identity_ok and assignment_ok,
                pulse=contact.pulse_limit,
                repetition=contact.repetition_limit,
                pulse_loss=contact.pulse_loss_limit,
            )
        )
    initial = connector_initial_temperature_check(
        contact,
        f"{base}/contact-{contact.id}/thermal",
        applicable=identity_ok and assignment_ok,
    )
    if initial is not None:
        checks.append(initial)
    if contact.pulse_thermal_budget is not None:
        assert contact.loss_limit is not None and contact.pulse_limit is not None
        transient_loss = transient_contact_loss(contact.loss_limit, contact.pulse_loss_limit)
        if contact.periodic_thermal_budget is not None:
            assert contact.repetition_limit is not None
            checks.extend(
                connector_periodic_thermal_checks(
                    transient_loss,
                    contact.pulse_limit,
                    contact.repetition_limit,
                    contact.pulse_thermal_budget,
                    contact.periodic_thermal_budget,
                    f"{base}/contact-{contact.id}/periodic-thermal",
                    contact_temperature_ceiling_c=contact.thermal_limit.maximum_contact_temperature_c
                    if contact.thermal_limit is not None
                    else None,
                    applicable=identity_ok
                    and assignment_ok
                    and (initial is None or initial.status == "PASS"),
                )
            )
        else:
            checks.extend(
                connector_pulse_thermal_checks(
                    transient_loss,
                    contact.pulse_limit,
                    contact.pulse_thermal_budget,
                    f"{base}/contact-{contact.id}/pulse-thermal",
                    contact_temperature_ceiling_c=contact.thermal_limit.maximum_contact_temperature_c
                    if contact.thermal_limit is not None
                    else None,
                    applicable=identity_ok
                    and assignment_ok
                    and (initial is None or initial.status == "PASS"),
                    repeated=contact.repetition_limit is not None,
                )
            )
    if contact.current_derating is not None:
        linked = connector_derating_thermal_link(
            contact,
            f"{base}/contact-{contact.id}/current-derating",
            applicable=identity_ok and assignment_ok,
        )
        if linked is not None:
            checks.append(linked)
        checks.extend(
            connector_current_derating_checks(
                contact.current_derating,
                contact.maximum_expected_current_a,
                contact.rated_current_a,
                contact.derated_allowable_current_a,
                contact.maximum_utilization_fraction,
                f"{base}/contact-{contact.id}/current-derating",
                applicable=identity_ok and assignment_ok,
            )
        )
    return tuple(checks)
