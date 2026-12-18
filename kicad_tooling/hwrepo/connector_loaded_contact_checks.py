"""Check reviewed thermal current limits for simultaneous connector loads."""

from .closed_interval_coverage import first_interval_gap
from .connector_contact_rating_models import ConnectorContactRatingRequirement
from .electrical_report_models import ElectricalCheck
from .rating_utilization import exact_measure


def loaded_contact_checks(
    requirement: ConnectorContactRatingRequirement, valid_contacts: set[str], base: str
) -> tuple[ElectricalCheck, ...]:
    """Require ambient coverage at the reviewed loaded-contact count."""
    contacts = {c.id.casefold(): c for c in requirement.contacts}
    checks: list[ElectricalCheck] = []
    for population in requirement.loaded_contact_populations:
        prefix = f"{base}/loaded-{population.id}"
        count = len(population.contact_ids)
        if not all(id_.casefold() in valid_contacts for id_ in population.contact_ids):
            checks.extend(
                ElectricalCheck(
                    id=f"{prefix}/{name}",
                    status="NOT_APPLICABLE",
                    detail="Loaded-contact comparison requires valid native contacts.",
                )
                for name in ("coverage", "current", "rating-ceiling")
            )
            continue
        limits = tuple(
            limit
            for limit in population.limits
            if limit.minimum_loaded_contacts <= count <= limit.maximum_loaded_contacts
            and limit.minimum_ambient_c <= population.maximum_ambient_c
            and limit.maximum_ambient_c >= population.minimum_ambient_c
        )
        gap = first_interval_gap(
            population.minimum_ambient_c,
            population.maximum_ambient_c,
            ((limit.minimum_ambient_c, limit.maximum_ambient_c) for limit in limits),
        )
        checks.append(
            ElectricalCheck(
                id=f"{prefix}/coverage",
                status="FAIL" if gap is not None else "PASS",
                detail=(
                    f"No reviewed {count}-contact limit over {gap[0]:g}–{gap[1]:g} °C."
                    if gap is not None
                    else f"Reviewed limits cover {count} loaded contacts and the ambient range."
                ),
            )
        )
        excessive_limits = sorted(
            id_
            for id_ in population.contact_ids
            if any(
                exact_measure(limit.allowable_current_per_contact_a)
                > exact_measure(contacts[id_.casefold()].rated_current_a)
                for limit in limits
            )
        )
        checks.append(
            ElectricalCheck(
                id=f"{prefix}/rating-ceiling",
                status="NOT_APPLICABLE"
                if gap is not None
                else "FAIL"
                if excessive_limits
                else "PASS",
                detail=(
                    "Complete ambient coverage is required."
                    if gap is not None
                    else f"Thermal allowances exceed source-rated contact current for: {', '.join(excessive_limits)}."
                    if excessive_limits
                    else "Applicable thermal allowances fit the source-rated contact current ceilings."
                ),
            )
        )
        exceeded = sorted(
            id_
            for id_ in population.contact_ids
            if any(
                exact_measure(contacts[id_.casefold()].maximum_expected_current_a)
                > exact_measure(limit.allowable_current_per_contact_a)
                * exact_measure(population.maximum_utilization_fraction)
                for limit in limits
            )
        )
        checks.append(
            ElectricalCheck(
                id=f"{prefix}/current",
                status="NOT_APPLICABLE" if gap is not None else "FAIL" if exceeded else "PASS",
                detail=(
                    "Complete ambient coverage is required."
                    if gap is not None
                    else f"Contacts exceeding an applicable thermal bound: {', '.join(exceeded)}."
                    if exceeded
                    else f"All reviewed contact loads fit the applicable thermal limits. Basis: {population.population_basis}."
                ),
            )
        )
    return tuple(checks)
