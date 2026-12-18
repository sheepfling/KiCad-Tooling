"""Check completeness of explicitly reviewed contact-loss combinations."""

from itertools import combinations, islice
from math import comb

from .connector_contact_rating_models import ConnectorContactGroupCurrentLimit
from .electrical_report_models import ElectricalCheck


def multiple_open_coverage(
    group: ConnectorContactGroupCurrentLimit, base: str
) -> ElectricalCheck | None:
    size = group.required_multiple_open_scenario_size
    if size is None:
        return None
    contacts = tuple(sorted(group.contact_ids, key=str.casefold))
    covered = {
        frozenset(name.casefold() for name in scenario.open_contact_ids)
        for scenario in group.multiple_open_scenarios
        if len(scenario.open_contact_ids) == size
    }
    required = comb(len(contacts), size)
    missing = required - len(covered)
    examples = (
        tuple(
            "+".join(names)
            for names in islice(
                (
                    names
                    for names in combinations(contacts, size)
                    if frozenset(name.casefold() for name in names) not in covered
                ),
                10,
            )
        )
        if missing
        else ()
    )
    return ElectricalCheck(
        id=f"{base}/multiple-open-coverage",
        status="PASS" if missing == 0 else "FAIL",
        detail=(
            f"Reviewed {len(covered)} of {required} loss sets of size {size}."
            + (f" Missing examples: {', '.join(examples)}." if examples else "")
        ),
    )
