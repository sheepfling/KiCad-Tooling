"""Apply loaded-contact limits to reviewed open-contact scenarios."""

from .connector_contact_rating_models import ConnectorContactRatingRequirement
from .connector_current_allocation_models import ConnectorCurrentAllocation
from .connector_loaded_contact_checks import loaded_contact_checks
from .electrical_report_models import ElectricalCheck


def scenario_population_checks(
    requirement: ConnectorContactRatingRequirement,
    allocation: ConnectorCurrentAllocation,
    opened: set[str],
    valid_contacts: set[str],
    base: str,
) -> tuple[ElectricalCheck, ...]:
    """Re-evaluate population count and current after specified contacts open."""
    lost = {name.casefold() for name in opened}
    currents = {item.contact_id.casefold(): item.current_a for item in allocation.contacts}
    populations = tuple(
        population.model_copy(
            update={
                "contact_ids": tuple(
                    id_ for id_ in population.contact_ids if id_.casefold() not in lost
                )
            }
        )
        for population in requirement.loaded_contact_populations
        if any(
            id_.casefold() in lost or id_.casefold() in currents for id_ in population.contact_ids
        )
        and any(id_.casefold() not in lost for id_ in population.contact_ids)
    )
    if not populations:
        return ()
    contacts = tuple(
        contact.model_copy(update={"maximum_expected_current_a": currents[contact.id.casefold()]})
        if contact.id.casefold() in currents
        else contact
        for contact in requirement.contacts
        if contact.id.casefold() not in lost
    )
    scenario = requirement.model_copy(
        update={"contacts": contacts, "loaded_contact_populations": populations}
    )
    return loaded_contact_checks(scenario, valid_contacts - lost, base)
